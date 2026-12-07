import json
from datetime import date
from pathlib import Path

from trendfeed.models import Item
from trendfeed.sources.apps import (
    APP_SUMMARY_MAX, app_summary, fetch_app_details, fetch_appstore_ranking, lookup_url, trending_apps,
)
from tests.test_rss import FakeSession

FIX = Path(__file__).parent / "fixtures"
AS = (FIX / "sample_appstore.json").read_text(encoding="utf-8")
LOOKUP = (FIX / "sample_lookup.json").read_text(encoding="utf-8")
AS_URL = "https://rss.marketingtools.apple.com/api/v2/kr/apps/top-free/100/apps.json"
LOOKUP_URL = "https://itunes.apple.com/lookup?country=kr&id=111,222,333,444"
TODAY = date(2026, 12, 6)


# ---------- 순위 ----------

def test_fetch_appstore_ranking_parses_fixture():
    items = fetch_appstore_ranking(FakeSession({AS_URL: AS}))
    assert [i.extra["rank"] for i in items] == [1, 2, 3, 4]
    a, b, c, _ = items
    assert a.section == "new_apps" and a.source == "App Store"
    assert a.title == "피클: 나만의 AI 에이전트" and a.url == "https://apps.apple.com/kr/app/id111"
    assert a.extra["app_id"] == "111" and a.extra["icon"] == "https://img/111.png"
    assert a.extra["released"] == "2026-08-10" and "released" not in c.extra
    assert "genre" not in a.extra and b.extra["genre"] == "생산성"


def test_fetch_appstore_ranking_error_returns_empty():
    assert fetch_appstore_ranking(FakeSession(exc=RuntimeError("x"))) == []
    assert fetch_appstore_ranking(FakeSession({AS_URL: "not json"})) == []


def test_fetch_appstore_ranking_retries_once_after_timeout():
    """순위 API가 가끔 응답을 안 줘서(12-07 ReadTimeout) 한 번 더 받는다. 두 번 다 실패하면 빈 목록."""
    class Flaky(FakeSession):
        calls = 0

        def get(self, url, timeout=None, **kw):
            Flaky.calls += 1
            if Flaky.calls == 1:
                raise TimeoutError("read timeout")
            return super().get(url, timeout, **kw)
    errors = []
    assert len(fetch_appstore_ranking(Flaky({AS_URL: AS}), errors=errors)) == 4
    assert Flaky.calls == 2 and errors == []
    errors = []
    assert fetch_appstore_ranking(FakeSession(exc=TimeoutError("x")), errors=errors) == []
    assert errors == ["TimeoutError"]


# ---------- 상세(lookup) ----------

def test_lookup_url_joins_ids():
    assert lookup_url(["111", "222", "333", "444"]) == LOOKUP_URL


def test_fetch_app_details_parses_fixture():
    d = fetch_app_details(["111", "222", "333", "444"], FakeSession({LOOKUP_URL: LOOKUP}))
    assert set(d) == {"111", "222", "444"}  # 333은 상세가 없다
    p = d["111"]
    assert p["released"] == date(2026, 8, 10)
    assert p["genre"] == "생산성" and p["game"] is False
    assert p["icon"] == "https://img/111-512.jpg"  # 512px 우선
    assert p["summary"].startswith("피클을 소개합니다. 질문에 답하는")
    assert d["222"]["icon"] == "https://img/222-100.png"  # 512가 없으면 100
    assert d["444"]["game"] is True


def test_fetch_app_details_error_logs_and_returns_empty():
    errors: list = []
    assert fetch_app_details(["111"], FakeSession(exc=RuntimeError("down")), errors=errors) == {}
    assert errors == ["RuntimeError"]
    assert fetch_app_details(["111"], FakeSession({lookup_url(["111"]): "<html>"})) == {}


def test_fetch_app_details_without_ids_makes_no_call():
    assert fetch_app_details([], FakeSession(exc=AssertionError("called"))) == {}


def test_app_summary_cleans_bullets_and_caps_length():
    s = app_summary("■ 첫 줄 소개\n\n  · 둘째 줄 – 설명\r\n▶ 셋째 <b>줄</b>")
    assert s == "첫 줄 소개\n둘째 줄 – 설명\n셋째 줄"
    assert len(app_summary("가" * 1000)) <= APP_SUMMARY_MAX
    assert app_summary(None) == ""


# ---------- 분류와 순서 ----------

def app(app_id, rank, genre=None, released=None):
    extra = {"app_id": app_id, "rank": rank, "icon": f"https://img/{app_id}.png"}
    if genre:
        extra["genre"] = genre
    if released:
        extra["released"] = released
    return Item("new_apps", "App Store", f"앱 {app_id}", f"https://apps.apple.com/kr/app/id{app_id}",
                None, "", extra)


def detail(released=None, genre="생산성", game=False, summary="", icon=None):
    return {"released": released, "genre": genre, "game": game, "summary": summary, "icon": icon}


def labels(items):
    return [(i.extra["app_id"], i.extra["trend"]) for i in items]


def test_trending_apps_labels_and_orders_by_priority():
    ranking = [app(str(n), n) for n in range(1, 31)]
    prev = [str(n) for n in range(1, 31) if n not in (4, 9)] + ["99"]  # 4, 9는 어제 순위에 없었다
    # 25위였던 3이 3위로(22계단), 20위였던 5가 5위로(15계단), 12위였던 2가 2위로(10계단)
    prev.remove("3"); prev.insert(24, "3")
    prev.remove("5"); prev.insert(19, "5")
    prev.remove("2"); prev.insert(11, "2")
    details = {
        "7": detail(released=date(2026, 3, 1)),
        "20": detail(released=date(2026, 11, 1)),          # 더 최근 출시가 앞
        "21": detail(released=date(2025, 12, 5)),          # 366일 전: 새로 나온 앱 아님
        "4": detail(released=date(2026, 12, 1)),           # 신규 진입이면서 새 앱 -> 새 앱
    }
    got = trending_apps(ranking, prev, details, TODAY)
    assert labels(got) == [
        ("4", "새로 나온 앱"), ("20", "새로 나온 앱"), ("7", "새로 나온 앱"),
        ("9", "순위 새로 진입"),
        ("3", "22계단 상승"), ("5", "15계단 상승"), ("2", "10계단 상승"),
    ]
    assert [i.extra["order"] for i in got] == list(range(7))


def test_trending_apps_excludes_games():
    ranking = [app("1", 1, genre="게임"), app("2", 2), app("3", 3)]
    details = {"2": detail(released=date(2026, 11, 1), game=True),
               "3": detail(released=date(2026, 11, 1), genre="Games")}
    assert trending_apps(ranking, [], details, TODAY) == []
    assert trending_apps([app("1", 1, genre="게임", released="2026-11-01")], [], {}, TODAY) == []


def test_trending_apps_first_run_only_new_releases():
    ranking = [app("1", 1), app("2", 2)]
    got = trending_apps(ranking, [], {"2": detail(released=date(2026, 6, 1))}, TODAY)
    assert labels(got) == [("2", "새로 나온 앱")]


def test_trending_apps_new_entry_needs_rank_within_yesterdays_list():
    """어제 기준선이 50개뿐이면 오늘 51위 밖은 '새로 진입'인지 알 수 없다."""
    ranking = [app("a", 2), app("b", 3)]
    got = trending_apps(ranking, ["x", "y"], {}, TODAY)
    assert labels(got) == [("a", "순위 새로 진입")]


def test_trending_apps_uses_details_and_falls_back_to_ranking():
    ranking = [app("1", 1, genre="유틸리티", released="2026-09-01"), app("2", 2)]
    details = {"2": detail(released=date(2026, 10, 1), genre="생산성", summary="요약 문장.",
                           icon="https://img/2-512.jpg")}
    got = trending_apps(ranking, [], details, TODAY)
    by = {i.extra["app_id"]: i for i in got}
    assert [i.extra["app_id"] for i in got] == ["2", "1"]
    assert by["2"].summary == "요약 문장." and by["2"].extra["icon"] == "https://img/2-512.jpg"
    assert by["2"].extra["genre"] == "생산성"
    # 상세가 없으면 순위 피드의 출시일·장르·아이콘을 쓴다
    assert by["1"].extra["trend"] == "새로 나온 앱" and by["1"].extra["genre"] == "유틸리티"
    assert by["1"].extra["icon"] == "https://img/1.png" and by["1"].summary == ""
    assert by["1"].published is None  # 출시일을 발행일로 쓰면 14일 거르기에 걸린다
    json.dumps([i.to_dict() for i in got], ensure_ascii=False)  # pool·기록에 저장할 수 있어야 한다


def test_trending_apps_without_release_date_uses_rank_labels_only():
    ranking = [app("1", 1), app("2", 2)]
    got = trending_apps(ranking, ["9", "1", "8"], {}, TODAY)
    assert labels(got) == [("2", "순위 새로 진입")]
