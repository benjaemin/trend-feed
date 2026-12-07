from pathlib import Path

import pytest
import yaml

from trendfeed import main as main_mod
from trendfeed import notify
from trendfeed.models import DailyFeed

WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "daily.yml"


class FakeSession:
    def __init__(self):
        self.calls = []

    def post(self, url, json=None, timeout=None, **kw):
        self.calls.append((url, json, timeout))

        class R:
            def raise_for_status(self):
                pass
        return R()


def _feed(sections):
    return DailyFeed(date="2026-12-06", generated_at="x", try_today=None, sections=sections)


def test_send_telegram_skips_without_env(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    s = FakeSession()
    assert notify.send_telegram("hi", session=s) is False
    assert s.calls == []


def test_send_telegram_posts_payload(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "TOK")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
    s = FakeSession()
    assert notify.send_telegram("hi", session=s) is True
    url, body, timeout = s.calls[0]
    assert url == "https://api.telegram.org/botTOK/sendMessage"
    assert body == {"chat_id": "42", "text": "hi", "disable_web_page_preview": False}
    assert timeout == 10


def test_send_telegram_error_does_not_leak_token(monkeypatch, capsys):
    class Bad:
        def post(self, *a, **k):
            raise RuntimeError("https://api.telegram.org/botSECRET/x")
    assert notify.send_telegram("hi", token="SECRET", chat_id="1", session=Bad()) is False
    err = capsys.readouterr()
    assert "SECRET" not in err.err + err.out
    assert "RuntimeError" in err.err


def test_build_message_has_count_and_url():
    feed = _feed([
        {"id": "pm", "title": "PM", "cards": [{"title": "피엠"}]},
        {"id": "ai", "title": "AI 트렌드", "cards": [{"title": "첫 AI"}, {"title": "둘째"}]},
    ])
    assert notify.build_message(feed, "https://x.io/trend-feed/") == \
        "오늘 피드 3개 · 첫 AI\nhttps://x.io/trend-feed/"
    assert notify.build_message(feed, "") == "오늘 피드 3개 · 첫 AI"


def test_build_message_falls_back_to_first_card():
    feed = _feed([{"id": "pm", "title": "PM", "cards": [{"title": "피엠"}]}])
    assert notify.build_message(feed, "u") == "오늘 피드 1개 · 피엠\nu"


def test_run_sends_failure_message_when_pipeline_raises(monkeypatch):
    sent = []
    monkeypatch.setattr(main_mod, "send_telegram", lambda text, **k: sent.append(text) or True)

    def boom(*a, **k):
        raise ValueError("x")
    monkeypatch.setattr(main_mod, "run", boom)
    with pytest.raises(ValueError):
        main_mod.main(["--date", "2026-12-06"])
    assert sent == ["트렌드피드 생성 실패: ValueError"]


def test_main_success_sends_summary_and_dry_run_does_not(monkeypatch):
    sent = []
    monkeypatch.setattr(main_mod, "send_telegram", lambda text, **k: sent.append(text) or True)
    feed = _feed([{"id": "ai", "title": "AI 트렌드", "cards": [{"title": "T"}]}])
    monkeypatch.setattr(main_mod, "run", lambda *a, **k: feed)
    monkeypatch.setenv("PAGE_URL", "https://p/")
    main_mod.main(["--date", "2026-12-06"])
    assert sent == ["오늘 피드 1개 · T\nhttps://p/"]
    main_mod.main(["--date", "2026-12-06", "--dry-run"])
    assert len(sent) == 1


def test_workflow_yaml():
    text = WORKFLOW.read_text(encoding="utf-8")
    wf = yaml.safe_load(text)
    on = wf.get("on", wf.get(True))
    assert on["schedule"][0]["cron"] == "0 21 * * *"
    assert "workflow_dispatch" in on
    assert set(wf["jobs"]) == {"update-data", "deploy"}
    assert wf["jobs"]["deploy"]["needs"] == "update-data"
    assert wf["permissions"] == {"contents": "write", "pages": "write", "id-token": "write"}
    # 시크릿 값 하드코딩 금지: 키 이름은 secrets./vars. 참조로만 나온다
    for key in ("GEMINI_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"):
        assert f"{key}: ${{{{ secrets.{key} }}}}" in text
    env = wf["jobs"]["update-data"]["steps"]
    flat = [v for st in env for v in (st.get("env") or {}).values()]
    assert flat and all(str(v).startswith("${{ secrets.") or str(v).startswith("${{ vars.") for v in flat)


# ---------- I2·I9: 요약 대체와 출처 실패를 알림에 적는다 ----------

def test_build_message_reports_fallback_and_failed_sources():
    feed = _feed([{"id": "ai", "title": "AI 트렌드", "cards": [{"title": "첫 AI"}]}])
    assert notify.build_message(feed, "u", fallback=(2, 5), failed_sources=1) == \
        "오늘 피드 1개 · 첫 AI\n요약 대체 2/5 섹션 · 출처 실패 1\nu"
    assert notify.build_message(feed, "u", fallback=(0, 5), failed_sources=0) == "오늘 피드 1개 · 첫 AI\nu"
    assert notify.build_message(feed, "", fallback=(5, 5)) == "오늘 피드 1개 · 첫 AI\n요약 대체 5/5 섹션"


def test_main_passes_run_report_to_message(monkeypatch, capsys):
    sent = []
    monkeypatch.setattr(main_mod, "send_telegram", lambda text, **k: sent.append(text) or True)
    feed = _feed([{"id": "ai", "title": "AI 트렌드", "cards": [{"title": "T"}]}])

    def fake_run(*a, report=None, **k):
        report.update({"llm_sections": 5, "fallback_sections": 2, "failed_sources": ["X"]})
        return feed
    monkeypatch.setattr(main_mod, "run", fake_run)
    monkeypatch.setenv("PAGE_URL", "https://p/")
    main_mod.main(["--date", "2026-12-06"])
    assert sent == ["오늘 피드 1개 · T\n요약 대체 2/5 섹션 · 출처 실패 1\nhttps://p/"]
    out = capsys.readouterr()
    assert "요약 대체 2/5" in out.out + out.err and "X" in out.out + out.err


def test_workflow_alerts_on_failures_before_main_and_rebases_before_push():
    wf = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    for job in ("update-data", "deploy"):
        steps = wf["jobs"][job]["steps"]
        alert = [s for s in steps if "failure()" in str(s.get("if", ""))]
        assert alert, job
        run = alert[0]["run"]
        assert "api.telegram.org" in run and "TELEGRAM_BOT_TOKEN" in run
        env = alert[0]["env"]
        assert env["TELEGRAM_BOT_TOKEN"] == "${{ secrets.TELEGRAM_BOT_TOKEN }}"
        assert "-v" not in run.split() and "--verbose" not in run  # 토큰이 든 URL을 찍지 않는다
    update = wf["jobs"]["update-data"]
    gen = next(s for s in update["steps"] if s.get("name") == "피드 생성")
    alert = next(s for s in update["steps"] if "failure()" in str(s.get("if", "")))
    assert gen.get("id") and f"steps.{gen['id']}.outcome != 'failure'" in alert["if"]  # 중복 알림 방지
    commit = next(s for s in update["steps"] if s.get("name") == "데이터 커밋")
    assert "git pull --rebase" in commit["run"]


def test_build_message_adds_basic_reading_line_and_skips_reading_in_count():
    feed = _feed([
        {"id": "reading", "title": "오늘의 읽을거리", "cards": [
            {"title": "PRD 쓰는 법", "kind": "basic"}, {"title": "RAG 입문", "kind": "fresh"}]},
        {"id": "ai", "title": "AI 트렌드", "cards": [{"title": "첫 AI"}]},
    ])
    assert notify.build_message(feed, "u") == "오늘 피드 1개 · 첫 AI\n오늘의 읽을거리 · PRD 쓰는 법\nu"
    only_fresh = _feed([{"id": "reading", "title": "오늘의 읽을거리",
                         "cards": [{"title": "RAG 입문", "kind": "fresh"}]},
                        {"id": "ai", "title": "AI 트렌드", "cards": [{"title": "첫 AI"}]}])
    assert notify.build_message(only_fresh, "") == "오늘 피드 1개 · 첫 AI"


def test_build_message_appends_check_block_only_when_needed():
    feed = _feed([{"id": "ai", "title": "AI 트렌드", "cards": [{"title": "첫 AI"}]}])
    assert notify.build_message(feed, "u", checks=["기초 읽을거리 3일치 남음", "새 용어 후보: A2A"]) == \
        "오늘 피드 1개 · 첫 AI\nu\n\n점검\n· 기초 읽을거리 3일치 남음\n· 새 용어 후보: A2A"
    assert notify.build_message(feed, "u", checks=[]) == "오늘 피드 1개 · 첫 AI\nu"


def test_main_passes_checks_to_message(monkeypatch):
    sent = []
    monkeypatch.setattr(main_mod, "send_telegram", lambda text, **k: sent.append(text) or True)
    feed = _feed([{"id": "ai", "title": "AI 트렌드", "cards": [{"title": "T"}]}])

    def fake_run(*a, report=None, **k):
        report.update({"checks": ["출처 실패 3일째: 긱뉴스"]})
        return feed
    monkeypatch.setattr(main_mod, "run", fake_run)
    monkeypatch.setenv("PAGE_URL", "https://p/")
    main_mod.main(["--date", "2026-12-06"])
    assert sent == ["오늘 피드 1개 · T\nhttps://p/\n\n점검\n· 출처 실패 3일째: 긱뉴스"]
