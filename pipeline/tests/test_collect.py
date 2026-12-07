from pathlib import Path

from trendfeed import collect, config
from tests.test_rss import FakeSession, FakeResp

FIX = Path(__file__).parent / "fixtures"
RSS = (FIX / "sample_rss.xml").read_text(encoding="utf-8")
ATOM = (FIX / "sample_atom_ko.xml").read_text(encoding="utf-8")


class MapSession(FakeSession):
    def get(self, url, timeout=None, **kw):
        if url == "dead":
            raise RuntimeError("dead")
        return FakeResp(self.mapping[url])


def test_collect_survives_dead_feed(monkeypatch):
    monkeypatch.setattr(config, "SOURCES", {"ai": [
        {"url": "dead", "name": "죽은 곳"},
        {"url": "ok", "name": "산 곳"},
    ]})
    out = collect.collect_all(MapSession({"ok": RSS}))
    assert [i.title for i in out["ai"]] == ["오픈AI, 새 모델 공개", "팬톤 올해의 색"]


def test_collect_filters_non_ai_for_filtered_sources(monkeypatch):
    monkeypatch.setattr(config, "SOURCES", {
        "adoption": [{"url": "k", "name": "블로그", "filter": "ai"}],
        "pm": [{"url": "k", "name": "블로그"}],
    })
    out = collect.collect_all(MapSession({"k": ATOM}))
    assert [i.title for i in out["adoption"]] == ["사내 챗봇 1년 운영기"]
    assert len(out["pm"]) == 2


def test_collect_keys_only_sections_with_sources(monkeypatch):
    monkeypatch.setattr(config, "SOURCES", {"ai": [{"url": "ok", "name": "x"}]})
    assert list(collect.collect_all(MapSession({"ok": RSS}))) == ["ai"]


def test_real_config_shape():
    for section, srcs in config.SOURCES.items():
        assert srcs
        for s in srcs:
            assert s["url"].startswith("http") and s["name"]
            assert s.get("filter") in (None, *collect.FILTERS)


def test_real_config_screens_general_feeds():
    by_name = {s["name"]: s.get("filter") for srcs in config.SOURCES.values() for s in srcs}
    for name in ("AI타임스", "AI포스트"):
        assert by_name[name] == "ai_news"
    for name in ("긱뉴스", "ZDNet Korea"):
        assert by_name[name] == "ai"
    for name in ("블로터", "바이라인네트워크", "모비인사이드", "테크M"):
        assert by_name[name] == "app"
    assert by_name["요즘IT"] == "pm"


def test_real_config_is_korean_only():
    """영어 출처는 뺐다(2026-12-07). 서핏은 ai·pm 두 곳에 같은 피드로 들어가고 필터가 섹션을 나눈다."""
    names = {s["name"] for srcs in config.SOURCES.values() for s in srcs}
    for gone in ("OpenAI", "Google DeepMind", "Google AI", "Hugging Face", "Microsoft Research", "TechCrunch AI",
                 "The Verge AI", "TechCrunch Apps", "The Verge", "9to5Mac", "Lenny's Newsletter", "Product Talk"):
        assert gone not in names
    surfit = [(sec, s["filter"]) for sec, srcs in config.SOURCES.items() for s in srcs if s["name"] == "서핏"]
    assert sorted(surfit) == [("ai", "surfit_ai"), ("pm", "surfit_pm")]
    gnews = {sec: [s for s in srcs if s.get("google_news")] for sec, srcs in config.SOURCES.items()}
    assert [s["filter"] for s in gnews["adoption"]] == ["adoption_news"]
    assert [s["filter"] for s in gnews["app_update"]] == ["app_news"]  # 앱 새 기능 보충(2026-12-07)
    assert not gnews["ai"] and not gnews["pm"]
    for s in gnews["adoption"] + gnews["app_update"]:
        assert s["url"].startswith("https://news.google.com/rss/search?q=") and s["url"].endswith("&ceid=KR:ko")


def test_collect_drops_english_titles(monkeypatch):
    monkeypatch.setattr(config, "SOURCES", {"adoption": [{"url": "a", "name": "당근 테크"}]})
    sess = MapSession({"a": _rss(("Closing the GitHub Actions Monitoring Gap", ""),
                                 ("GitHub Actions 모니터링의 빈칸: Exporter로 ARC Runner 관측하기", ""))})
    report = []
    out = collect.collect_all(sess, report=report)
    assert [i.title for i in out["adoption"]] == ["GitHub Actions 모니터링의 빈칸: Exporter로 ARC Runner 관측하기"]
    assert report[0]["fetched"] == 2 and report[0]["kept"] == 1


def test_collect_google_news_source(monkeypatch):
    from tests.test_rss import GNEWS
    monkeypatch.setattr(config, "SOURCES", {"adoption": [
        {"url": "g", "name": "구글 뉴스", "filter": "adoption_news", "google_news": True}]})
    out = collect.collect_all(MapSession({"g": GNEWS}))
    assert [(i.title, i.source) for i in out["adoption"]] == [
        ("NH농협은행, 기업뱅킹에 생성형 AI 도입", "코리아리포트"),
        ("SK브로드밴드, ‘B world’ 전면 개편…AI 도입", "moneystorm.kr"),
    ]


def test_collect_surfit_goes_to_one_section(monkeypatch):
    xml = ("<rss version='2.0'><channel>"
           "<item><title>쏘픽 PM이 AI 에이전트로 풀어 본 문제</title><link>https://s/1</link>"
           "<category>프로덕트 관리</category><category>AI 트렌드</category></item>"
           "<item><title>오픈웨이트 모델은 얼마나 뒤처져 있나</title><link>https://s/2</link>"
           "<category>AI 트렌드</category></item></channel></rss>")
    monkeypatch.setattr(config, "SOURCES", {
        "ai": [{"url": "s", "name": "서핏", "filter": "surfit_ai"}],
        "pm": [{"url": "s", "name": "서핏", "filter": "surfit_pm"}],
    })
    out = collect.collect_all(MapSession({"s": xml}))
    assert [i.url for i in out["ai"]] == ["https://s/2"]
    assert [i.url for i in out["pm"]] == ["https://s/1"]


def _rss(*titles):
    items = "".join(f"<item><title>{t}</title><link>https://ex.com/{i}</link>"
                    f"<description>{d}</description></item>" for i, (t, d) in enumerate(titles))
    return f"<rss version='2.0'><channel>{items}</channel></rss>"


def test_collect_applies_named_filters(monkeypatch):
    monkeypatch.setattr(config, "SOURCES", {
        "ai": [{"url": "a", "name": "카테고리", "filter": "ai_news"}],
        "app_update": [{"url": "b", "name": "종합", "filter": "app"}],
    })
    sess = MapSession({
        "a": _rss(("젠슨 황 의회 조사 녹취록 공개", "엔비디아 CEO가 AI 칩 관련 의회 조사에서 답했다."),
                  ("오픈AI, 새 모델 공개", "오픈AI가 GPT-6를 내놨다.")),
        "b": _rss(("에어팟 프로 3 최저가 특가", ""),
                  ("카카오톡, 친구탭 개편 업데이트", "")),
    })
    out = collect.collect_all(sess)
    assert [i.title for i in out["ai"]] == ["오픈AI, 새 모델 공개"]
    assert [i.title for i in out["app_update"]] == ["카카오톡, 친구탭 개편 업데이트"]


def test_new_apps_come_only_from_app_store_ranking():
    """신규 앱은 실행 단계에서 앱스토어 순위로만 만든다. RSS 출처는 없다(Product Hunt 제거)."""
    assert "new_apps" not in config.SOURCES
    assert not any("producthunt" in src["url"] for srcs in config.SOURCES.values() for src in srcs)


# ---------- I9: 출처마다 몇 개 왔는지, 실패했는지 남긴다 ----------

def test_collect_reports_each_source(monkeypatch, capsys):
    monkeypatch.setattr(config, "SOURCES", {"ai": [
        {"url": "dead", "name": "죽은 곳"},
        {"url": "ok", "name": "산 곳", "filter": "ai"},
    ]})
    report = []
    collect.collect_all(MapSession({"ok": RSS}), report=report)
    assert report == [
        {"section": "ai", "name": "죽은 곳", "fetched": 0, "kept": 0, "error": "RuntimeError"},
        {"section": "ai", "name": "산 곳", "fetched": 2, "kept": 1, "error": None},
    ]
    err = capsys.readouterr().err
    assert "[collect] 죽은 곳: FAIL RuntimeError" in err
    assert "[collect] 산 곳: 2 items, kept 1" in err


def test_fetch_feed_records_http_status():
    from trendfeed.sources.rss import fetch_feed
    from tests.test_rss import FakeSession

    class R:
        status_code = 404

        def raise_for_status(self):
            e = RuntimeError("404 https://feed")
            e.response = self
            raise e
    errors = []
    s = FakeSession({})
    s.get = lambda url, timeout=None, **kw: R()
    assert fetch_feed("u", "ai", "x", session=s, errors=errors) == []
    assert errors == ["RuntimeError HTTP 404"]


# ---------- pool에 남은 글도 지금 규칙으로 다시 거른다 ----------

def test_pool_keep_rechecks_current_source_filter(monkeypatch):
    from trendfeed.models import Item
    monkeypatch.setattr(config, "SOURCES", {
        "app_update": [{"url": "b", "name": "바이라인네트워크", "filter": "app"}],
        "adoption": [{"url": "g", "name": "구글 뉴스", "filter": "adoption_news", "google_news": True}],
    })

    def item(section, source, title, **extra):
        return Item(section, source, title, "https://x/1", None, "", extra)
    assert not collect.pool_keep(item("app_update", "바이라인네트워크",
                                      "[플레이BN] 풍성하게 차린 판타지 서브컬처, 넥슨 ‘아주르 프로밀리아’"))
    assert collect.pool_keep(item("app_update", "바이라인네트워크", "카카오톡, 친구탭 개편 업데이트"))
    assert not collect.pool_keep(item("app_update", "9to5Mac", "HomeView is great"))  # 영어 글
    assert collect.pool_keep(item("pm", "블로그", "PM 글 1"))  # 지금 설정에 없는 출처는 한국어면 둔다
    # 구글 뉴스 글은 출처가 매체명이라 via로 찾는다
    assert not collect.pool_keep(item("adoption", "연합뉴스", "식약처, 의약품 허가에 AI 도입", via="구글 뉴스"))
    assert collect.pool_keep(item("adoption", "코리아리포트", "NH농협은행, 기업뱅킹에 생성형 AI 도입", via="구글 뉴스"))


def test_app_news_filter_uses_app_feature_rule(monkeypatch):
    from tests.test_rss import FakeResp  # noqa: F401
    xml = ("<rss version='2.0'><channel>"
           "<item><title>카카오톡, 6차 정기 업데이트 - 이투데이</title><link>https://news.google.com/a</link>"
           "<source url='https://www.etoday.co.kr'>이투데이</source></item>"
           "<item><title>쿠팡, 와우카드 출시 3주년 경품 행사 - 로이슈</title><link>https://news.google.com/b</link>"
           "<source url='https://www.lawissue.co.kr'>로이슈</source></item></channel></rss>")
    monkeypatch.setattr(config, "SOURCES", {"app_update": [
        {"url": "g", "name": "구글 뉴스", "filter": "app_news", "google_news": True}]})
    out = collect.collect_all(MapSession({"g": xml}))
    assert [(i.title, i.source, i.extra["supplement"]) for i in out["app_update"]] == [
        ("카카오톡, 6차 정기 업데이트", "이투데이", True)]
