import json
from datetime import date
from pathlib import Path

from trendfeed import collect, config, main
from trendfeed.history import History
from trendfeed.schema import validate_feed
from tests.test_images import Resp

FIX = Path(__file__).parent / "fixtures"
RSS = (FIX / "sample_rss.xml").read_text(encoding="utf-8")
AS = (FIX / "sample_appstore.json").read_text(encoding="utf-8")
LOOKUP = (FIX / "sample_lookup.json").read_text(encoding="utf-8")
AS_URL = "https://rss.marketingtools.apple.com/api/v2/kr/apps/top-free/100/apps.json"
LOOKUP_PREFIX = "https://itunes.apple.com/lookup?"
# 어제 순위: 111·222는 없었고 333은 13위였다 -> 222 순위 새로 진입, 333 10계단 상승
PREV = ["999"] + [f"x{n}" for n in range(11)] + ["333"]


class RouteSession:
    def __init__(self):
        self.calls = []

    def get(self, url, timeout=None, **kw):
        self.calls.append(url)
        if url == "rss-ai":
            return Resp(RSS)
        if url == AS_URL:
            return Resp(AS)
        if url.startswith(LOOKUP_PREFIX):
            return Resp(LOOKUP)
        return Resp('<meta property="og:image" content="/og.png">')


def test_run_dry_run_end_to_end(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "SOURCES", {"ai": [{"url": "rss-ai", "name": "샘플"}]})
    out, state = tmp_path / "data", tmp_path / "state" / "history.json"
    h = History(appstore_prev_ids=PREV)
    h.save(state)
    sess = RouteSession()
    feed = main.run(date(2026, 12, 6), out, state, dry_run=True, session=sess)
    f = out / "2026-12-06.json"
    assert f.exists() and (out / "index.json").exists() and (out / "dates.json").exists()
    d = json.loads(f.read_text(encoding="utf-8"))
    assert validate_feed(d) == []
    assert d == feed.to_dict()
    ids = [s["id"] for s in d["sections"]]
    assert "ai" in ids and "new_apps" in ids
    images = [c["image"] for s in d["sections"] for c in s["cards"]]
    assert "https://example.com/a.png" in images  # RSS 썸네일은 유지
    assert "https://example.com/og.png" in images  # og:image로 채움
    assert d["generated_at"].endswith("Z")
    assert json.loads((out / "dates.json").read_text(encoding="utf-8")) == ["2026-12-06"]
    saved = History.load(state)
    assert saved.appstore_prev_ids == ["111", "222", "333", "444"]
    assert saved.shown
    apps = next(s["cards"] for s in d["sections"] if s["id"] == "new_apps")
    # 새로 나온 앱 > 순위 새로 진입 > 계단 상승. 게임(444)은 뺀다.
    assert [(c["title"], c["rank"], c["trend"]) for c in apps] == [
        ("피클: 나만의 AI 에이전트", 1, "새로 나온 앱"),
        ("Claude by Anthropic", 2, "순위 새로 진입"),
        ("Mira - 일정 정리 앱", 3, "10계단 상승"),
    ]
    pickle, claude, mira = apps
    assert pickle["icon"] == "https://img/111-512.jpg" and pickle["genre"] == "생산성"
    assert pickle["url"] == "https://apps.apple.com/kr/app/id111"
    assert pickle["one_liner"].startswith("질문에 답하는 데서")  # '피클을 소개합니다.'는 건너뛴다
    assert mira["icon"] == "https://img/333.png" and mira["genre"] == "유틸리티"  # 상세 없음 -> 순위 피드 값
    # 키가 없으면 오늘 써볼 것은 신규 앱 1위
    assert d["try_today"]["card_id"] == pickle["id"] and d["try_today"]["link"] == pickle["url"]
    assert sess.calls.count(AS_URL) == 1 and sum(u.startswith(LOOKUP_PREFIX) for u in sess.calls) == 1


def test_run_without_lookup_still_lists_apps_and_reports_it(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "SOURCES", {"ai": [{"url": "rss-ai", "name": "샘플"}]})

    class S(RouteSession):
        def get(self, url, timeout=None, **kw):
            if url.startswith(LOOKUP_PREFIX):
                raise RuntimeError("down")
            return super().get(url, timeout, **kw)

    state = tmp_path / "h.json"
    History(appstore_prev_ids=PREV).save(state)
    report = {}
    feed = main.run(date(2026, 12, 6), tmp_path / "d", state, dry_run=True, session=S(), report=report)
    apps = next(s["cards"] for s in feed.to_dict()["sections"] if s["id"] == "new_apps")
    # 출시일은 순위 피드 값으로 판정한다. 게임 여부를 모르는 444도 출시일이 있어 남는다.
    assert [(c["title"], c["trend"]) for c in apps] == [
        ("퍼즐왕", "새로 나온 앱"), ("피클: 나만의 AI 에이전트", "새로 나온 앱"),
        ("Claude by Anthropic", "순위 새로 진입"), ("Mira - 일정 정리 앱", "10계단 상승"),
    ]
    assert apps[1]["icon"] == "https://img/111.png"
    assert report["failed_sources"] == ["App Store 상세"]


def test_run_does_not_backfill_new_apps_from_pool(tmp_path, monkeypatch):
    """순위 비교 라벨은 그날만 맞으므로 신규 앱은 pool에 넣지도, 꺼내 쓰지도 않는다."""
    from trendfeed.models import Item, card_id
    monkeypatch.setattr(config, "SOURCES", {"ai": [{"url": "rss-ai", "name": "샘플"}]})
    state = tmp_path / "h.json"
    h = History(appstore_prev_ids=PREV)
    old = Item("new_apps", "Product Hunt", "Old PH app", "https://ph.example/old", None, "옛 앱.")
    h.pool[card_id(old.url)] = {"item": old.to_dict(), "first_seen": "2026-12-05"}
    h.save(state)
    feed = main.run(date(2026, 12, 6), tmp_path / "d", state, dry_run=True, session=RouteSession())
    apps = next(s["cards"] for s in feed.to_dict()["sections"] if s["id"] == "new_apps")
    assert "Old PH app" not in [c["title"] for c in apps]
    assert not any(v["item"]["section"] == "new_apps" and v["item"]["source"] == "App Store"
                   for v in History.load(state).pool.values())


def test_failed_ranking_keeps_baseline(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "SOURCES", {"ai": [{"url": "rss-ai", "name": "샘플"}]})

    class S(RouteSession):
        def get(self, url, timeout=None, **kw):
            if url == AS_URL:
                raise RuntimeError("down")
            return super().get(url, timeout, **kw)

    state = tmp_path / "h.json"
    History(appstore_prev_ids=["111"]).save(state)
    report = {}
    main.run(date(2026, 12, 6), tmp_path / "d", state, dry_run=True, session=S(), report=report)
    assert History.load(state).appstore_prev_ids == ["111"]
    assert report["failed_sources"] == ["App Store"]


def test_default_date_is_kst():
    from datetime import datetime, timezone
    assert main.today_kst(datetime(2026, 12, 5, 20, 0, tzinfo=timezone.utc)) == date(2026, 12, 6)


class ScreenClient:
    """요약 호출 하나로 거르기까지 하는 가짜 Gemini. 팬톤 글은 주제 밖이라고 답한다."""
    def __init__(self):
        self.prompts = []

    def generate_json(self, prompt):
        self.prompts.append(prompt)
        if "후보 목록(JSON)" in prompt:
            return {}
        items = json.loads(prompt[prompt.index("입력 글 목록(JSON):") + len("입력 글 목록(JSON):"):])
        return [{"idx": it["idx"], "title": f"요약 {it['idx']}",
                 "keep": "팬톤" not in it["title"],
                 "reject": "off_topic" if "팬톤" in it["title"] else None}
                for it in items]


def test_run_drops_llm_rejected_cards_and_remembers_them(tmp_path, monkeypatch):
    from trendfeed.models import card_id
    monkeypatch.setattr(config, "SOURCES", {"ai": [{"url": "rss-ai", "name": "샘플"}]})
    out, state = tmp_path / "data", tmp_path / "h.json"
    client = ScreenClient()
    feed = main.run(date(2026, 12, 6), out, state, dry_run=False, session=RouteSession(), client=client)
    ai = next(s for s in feed.to_dict()["sections"] if s["id"] == "ai")
    assert [c["url"] for c in ai["cards"]] == ["https://example.com/a"]
    saved = History.load(state)
    pantone = card_id("https://example.com/b")
    assert pantone in saved.shown and pantone not in saved.pool
    section_calls = [p for p in client.prompts if "입력 글 목록(JSON)" in p]
    assert len(section_calls) == 2  # 섹션당 호출 1번 그대로(ai, new_apps)


def test_rerun_same_day_reselects_same_cards(tmp_path, monkeypatch):
    """같은 날 다시 돌려도(키 오타를 고친 재실행 등) 첫 실행과 같은 카드를 낸다(I1)."""
    from trendfeed.models import Item
    monkeypatch.setattr(config, "SOURCES", {"ai": [{"url": "rss-ai", "name": "샘플"}]})
    state = tmp_path / "h.json"
    h = History(appstore_prev_ids=PREV)
    for n in (1, 2):  # pm은 pool 보충으로만 채워진다
        it = Item("pm", "블로그", f"PM 글 {n}", f"https://pm.example/{n}", None, "요약.")
        from trendfeed.models import card_id
        h.pool[card_id(it.url)] = {"item": it.to_dict(), "first_seen": "2026-12-05"}
    h.save(state)

    def ids(feed):
        return {s["id"]: [c["id"] for c in s["cards"]] for s in feed.to_dict()["sections"]}

    first = main.run(date(2026, 12, 6), tmp_path / "d1", state, dry_run=True, session=RouteSession())
    second = main.run(date(2026, 12, 6), tmp_path / "d2", state, dry_run=True, session=RouteSession())
    assert ids(first) == ids(second)
    assert "pm" in ids(second) and len(ids(second)["new_apps"]) == len(ids(first)["new_apps"]) == 3
    saved = History.load(state)
    assert saved.appstore_prev_ids == ["111", "222", "333", "444"]
    # 다음 날에는 어제 본 카드를 다시 내지 않는다
    third = main.run(date(2026, 12, 7), tmp_path / "d3", state, dry_run=True, session=RouteSession())
    assert not set(ids(third).get("pm", [])) & set(ids(first)["pm"])


def test_run_fills_empty_summary_from_page_description(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "SOURCES", {"ai": [{"url": "rss-empty", "name": "HF"}]})
    rss = ("<rss version='2.0'><channel><item><title>애시: 물리 AI 모델</title>"
           "<link>https://hf.example/ash</link><pubDate>Fri, 04 Dec 2026 09:00:00 +0000</pubDate>"
           "</item></channel></rss>")

    class S(RouteSession):
        def get(self, url, timeout=None, **kw):
            if url == "rss-empty":
                return Resp(rss)
            if url == "https://hf.example/ash":
                return Resp('<meta property="og:description" content="Ash runs on the edge. It is small.">')
            return super().get(url, timeout, **kw)

    feed = main.run(date(2026, 12, 6), tmp_path / "d", tmp_path / "h.json", dry_run=True, session=S())
    card = next(s for s in feed.to_dict()["sections"] if s["id"] == "ai")["cards"][0]
    assert card["summary"] == ["Ash runs on the edge.", "It is small."]


def test_run_scores_freshness_from_real_now_on_the_live_date(tmp_path, monkeypatch):
    """06:00 KST 실행이면 '24시간 안' 기준도 실제 지금이어야 한다(M1). 지난 날짜 재생성은 그날 끝 기준."""
    from datetime import datetime, timezone
    monkeypatch.setattr(config, "SOURCES", {"ai": [{"url": "rss-ai", "name": "샘플"}]})
    seen = []
    real = main.select_sections
    monkeypatch.setattr(main, "select_sections", lambda *a, **k: seen.append(k.get("now")) or real(*a, **k))
    today = main.today_kst()
    main.run(today, tmp_path / "d", tmp_path / "h.json", dry_run=True, session=RouteSession())
    assert seen[0] is not None and abs((datetime.now(timezone.utc) - seen[0]).total_seconds()) < 60
    main.run(date(2026, 12, 1), tmp_path / "d", tmp_path / "h2.json", dry_run=True, session=RouteSession())
    assert seen[1] is None


def test_run_reports_sources_and_fallbacks(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "SOURCES", {"ai": [{"url": "rss-ai", "name": "샘플"},
                                                   {"url": "dead", "name": "죽은 곳"}]})

    class S(RouteSession):
        def get(self, url, timeout=None, **kw):
            if url == "dead":
                raise RuntimeError("x")
            return super().get(url, timeout, **kw)

    class Broken:
        def generate_json(self, prompt):
            raise RuntimeError("quota")

    report = {}
    main.run(date(2026, 12, 6), tmp_path / "d", tmp_path / "h.json", dry_run=False, session=S(),
             client=Broken(), report=report)
    assert report["failed_sources"] == ["죽은 곳"]
    # ai와 신규 앱(첫 실행이라 새로 나온 앱만) 두 섹션
    assert report["llm_sections"] == 2 and report["fallback_sections"] == 2


def test_run_drops_pool_items_that_fail_current_filters(tmp_path, monkeypatch):
    """출처·규칙을 바꾸기 전 pool에 들어간 글이 보충으로 나오지 않게 실행 시작에 다시 거른다."""
    from trendfeed.models import Item, card_id
    monkeypatch.setattr(config, "SOURCES", {"app_update": [{"url": "rss-ai", "name": "바이라인네트워크",
                                                            "filter": "app"}]})
    state = tmp_path / "h.json"
    h = History(appstore_prev_ids=PREV)
    bad = Item("app_update", "바이라인네트워크", "[단독] 쿠팡 납품가, 이제 매달 다시 정한다", "https://b/1", None, "요약.")
    eng = Item("app_update", "9to5Mac", "HomeView widgets have room for improvement", "https://b/2", None, "요약.")
    ok = Item("app_update", "바이라인네트워크", "카카오톡, 친구탭 개편 업데이트", "https://b/3", None, "요약.")
    for it in (bad, eng, ok):
        h.pool[card_id(it.url)] = {"item": it.to_dict(), "first_seen": "2026-12-05"}
    h.save(state)
    feed = main.run(date(2026, 12, 6), tmp_path / "d", state, dry_run=True, session=RouteSession())
    app = next(s for s in feed.to_dict()["sections"] if s["id"] == "app_update")
    assert [c["url"] for c in app["cards"]] == ["https://b/3"]
    assert set(History.load(state).pool) <= {card_id("https://b/3")}


def test_run_without_key_matches_dry_run(tmp_path, monkeypatch):
    """키가 없으면 실제 실행도 dry-run과 같은 카드를 낸다(키 없는 경로가 기본이다)."""
    monkeypatch.setattr(config, "SOURCES", {"ai": [{"url": "rss-ai", "name": "샘플"}]})
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    for name in ("a", "b"):
        History(appstore_prev_ids=PREV).save(tmp_path / f"{name}.json")
    report = {}
    dry = main.run(date(2026, 12, 6), tmp_path / "d1", tmp_path / "a.json", dry_run=True, session=RouteSession())
    live = main.run(date(2026, 12, 6), tmp_path / "d2", tmp_path / "b.json", dry_run=False,
                    session=RouteSession(), report=report)
    d1, d2 = dry.to_dict(), live.to_dict()
    d1.pop("generated_at", None), d2.pop("generated_at", None)
    assert d1 == d2
    assert report.get("fallback_sections", 0) == 0


# ---------- 오늘의 읽을거리 ----------

READ_BASICS = [
    {"id": "b-p-aaa", "track": "기획", "topic_no": 2, "topic": "PRD 작성법·구성요소", "title": "PRD 처음 쓰기",
     "source": "요즘IT", "url": "https://basics.example/prd", "published": "2024-11", "learn": "PRD 구성요소"},
    {"id": "b-a-bbb", "track": "AI", "topic_no": 5, "topic": "RAG: 임베딩, 벡터DB, 청킹, 리랭킹",
     "title": "RAG 쉽게", "source": "토스 테크", "url": "https://basics.example/rag", "published": "2025-01",
     "learn": "검색 증강"},
]
PM_RSS = ("<rss version='2.0'><channel>" + "".join(
    f"<item><title>{t}</title><link>https://pm.example/{n}</link>"
    f"<pubDate>Sun, 06 Dec 2026 0{n}:00:00 +0000</pubDate><description>본문 {n}.</description></item>"
    for n, t in enumerate(["RAG 입문 가이드", "PRD 작성법 가이드", "유저 스토리 작성법 정리"], start=1)) + "</channel></rss>")


class ReadingSession(RouteSession):
    def get(self, url, timeout=None, **kw):
        if url == "rss-pm":
            self.calls.append(url)
            return Resp(PM_RSS)
        return super().get(url, timeout, **kw)


def _reading_setup(monkeypatch):
    from trendfeed import reading
    monkeypatch.setattr(config, "SOURCES", {"ai": [{"url": "rss-ai", "name": "샘플"}],
                                            "pm": [{"url": "rss-pm", "name": "블로그"}]})
    monkeypatch.setattr(reading, "load_basics", lambda path=None: READ_BASICS)


def test_run_adds_reading_section_first_without_llm(tmp_path, monkeypatch):
    _reading_setup(monkeypatch)
    state = tmp_path / "h.json"
    History(appstore_prev_ids=PREV).save(state)
    client = ScreenClient()
    feed = main.run(date(2026, 12, 6), tmp_path / "d", state, dry_run=False, session=ReadingSession(),
                    client=client)
    d = feed.to_dict()
    assert validate_feed(d) == []
    assert d["sections"][0]["id"] == "reading" and d["sections"][0]["title"] == "오늘의 읽을거리"
    basic, fresh = d["sections"][0]["cards"]
    assert (basic["id"], basic["kind"], basic["topic_no"], basic["topic_total"]) == ("b-p-aaa", "basic", 1, 1)
    # pm은 출처당 2개라 가장 오래된 글(RAG 입문 가이드)이 남고, 설명형이라 새 읽을거리가 된다
    pm = next(s for s in d["sections"] if s["id"] == "pm")
    assert "RAG 입문 가이드" not in [c["title"] for c in pm["cards"]]
    assert (fresh["kind"], fresh["title"], fresh["track"]) == ("fresh", "RAG 입문 가이드", "AI")
    # 읽을거리는 LLM에 보내지 않는다
    assert not any("PRD 처음 쓰기" in p or "RAG 입문 가이드" in p for p in client.prompts)
    assert d["try_today"]["card_id"] != basic["id"]
    saved = History.load(state)
    assert saved.reading_shown == {"b-p-aaa": "2026-12-06"}
    assert saved.reading_fresh[fresh["id"]]["topic"] == fresh["topic"]
    idx = json.loads((tmp_path / "d" / "index.json").read_text(encoding="utf-8"))
    assert any(e["id"] == "b-p-aaa" and e["section"] == "reading" for e in idx)


def test_run_reading_same_day_stable_next_day_advances(tmp_path, monkeypatch):
    _reading_setup(monkeypatch)
    state = tmp_path / "h.json"
    History(appstore_prev_ids=PREV).save(state)

    def reading_ids(feed):
        return [c["id"] for s in feed.to_dict()["sections"] if s["id"] == "reading" for c in s["cards"]]

    a = main.run(date(2026, 12, 6), tmp_path / "d1", state, dry_run=True, session=ReadingSession())
    b = main.run(date(2026, 12, 6), tmp_path / "d2", state, dry_run=True, session=ReadingSession())
    assert reading_ids(a) == reading_ids(b) and reading_ids(a)[0] == "b-p-aaa"
    c = main.run(date(2026, 12, 7), tmp_path / "d3", state, dry_run=True, session=ReadingSession())
    assert reading_ids(c)[0] == "b-a-bbb"
    assert set(reading_ids(c)[1:]).isdisjoint(reading_ids(a)[1:])  # 어제 새 글은 다시 안 나온다


def test_run_reports_maintenance_checks(tmp_path, monkeypatch):
    from trendfeed import checks
    _reading_setup(monkeypatch)
    monkeypatch.setattr(checks, "load_glossary", lambda path=None: [])
    state = tmp_path / "h.json"
    History(appstore_prev_ids=PREV).save(state)
    report = {}
    main.run(date(2026, 12, 6), tmp_path / "d", state, dry_run=True, session=ReadingSession(), report=report)
    # 기초 2개 중 1개를 써서 1일치 남음. 출처는 모두 성공.
    assert report["checks"][0] == "기초 읽을거리 1일치 남음"
    saved = History.load(state)
    assert saved.source_fail == {} and saved.term_seen  # 후보 낱말을 모았다
