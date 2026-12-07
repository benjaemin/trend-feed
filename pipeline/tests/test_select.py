from datetime import date, datetime, timedelta, timezone

from trendfeed.history import History
from trendfeed.models import Item, card_id
from trendfeed.select import COUNTS, mark_shown, select_sections

TODAY = date(2026, 12, 6)
NOW = datetime(2026, 12, 6, 12, tzinfo=timezone.utc)


def mk(n, section="ai", source=None, days=1, **extra):
    return Item(section, source or f"S{n}", f"제목 {n}", f"https://x.com/{section}/{n}",
                NOW - timedelta(days=days, minutes=n), extra=extra)


def sel(fresh, hist=None):
    return select_sections(fresh, hist or History(), TODAY, now=NOW)


def test_select_respects_max_counts():
    r = sel({"ai": [mk(i) for i in range(20)]})
    assert len(r["ai"]) == COUNTS["ai"][1] == 8


def test_select_limits_same_source():
    h = History()
    r = sel({"ai": [mk(i, source="Same") for i in range(10)]}, h)
    assert len(r["ai"]) == 2
    assert len(h.pool) == 8


def test_select_backfills_from_pool_within_14_days():
    h = History()
    for n in (1, 2):
        it = mk(n, "pm", days=3)
        h.pool[card_id(it.url)] = {"item": it.to_dict(), "first_seen": "2026-12-03"}
    r = sel({"pm": []}, h)
    assert len(r["pm"]) == 2
    assert all(i.extra["backfill"] is True for i in r["pm"])


def test_select_ignores_pool_older_than_14_days():
    h = History()
    it = mk(1, "pm", days=20)
    h.pool[card_id(it.url)] = {"item": it.to_dict(), "first_seen": "2026-11-16"}
    assert "pm" not in sel({}, h)


def test_select_hides_empty_section():
    assert "adoption" not in sel({"adoption": []})


def test_select_excludes_previously_shown_apps():
    h = History(apps={"mira": "2026-12-01", "appstore:9": "2026-12-01"})
    a = Item("new_apps", "PH", "Mira - 앱", "https://p.com/1", NOW)
    b = Item("new_apps", "App Store", "Other", "https://p.com/2", None, extra={"app_id": "9"})
    c = Item("new_apps", "PH", "Fresh", "https://p.com/3", NOW)
    r = sel({"new_apps": [a, b, c]}, h)
    assert [i.title for i in r["new_apps"]] == ["Fresh"]


def test_select_excludes_shown_cards_and_mark_shown():
    h = History()
    items = [mk(i, "adoption") for i in range(2)]
    r = sel({"adoption": items}, h)
    mark_shown(h, r, TODAY)
    assert len(h.shown) == 2
    assert "adoption" not in sel({"adoption": items}, h)


def test_mark_shown_records_new_apps():
    h = History()
    a = Item("new_apps", "PH", "Mira - 앱", "https://p.com/1", NOW)
    mark_shown(h, {"new_apps": [a]}, TODAY)
    assert h.apps == {"mira": "2026-12-06"}


def test_select_drops_items_older_than_14_days():
    h = History()
    r = sel({"ai": [mk(1, days=20), mk(2, days=2)]}, h)
    assert [i.title for i in r["ai"]] == ["제목 2"]
    assert len(h.pool) == 0


def test_select_handles_naive_and_none_published():
    naive = Item("ai", "A", "naive", "https://x.com/n", datetime(2026, 12, 6, 1, 0))
    none = Item("ai", "B", "none", "https://x.com/z", None)
    r = sel({"ai": [none, naive]})
    assert [i.title for i in r["ai"]] == ["naive", "none"]


def test_select_scores_coverage():
    a = mk(1, coverage=1)
    b = mk(2, coverage=2, days=5)
    r = sel({"ai": [a, b]})
    assert r["ai"][0].title == "제목 2"


def test_backfill_requires_published_within_14_days():
    h = History()
    old = mk(1, "pm", days=20)  # 발행 20일 전, 하지만 오늘 처음 봄
    h.pool[card_id(old.url)] = {"item": old.to_dict(), "first_seen": "2026-12-06"}
    ok = mk(2, "pm", days=3)
    h.pool[card_id(ok.url)] = {"item": ok.to_dict(), "first_seen": "2026-12-06"}
    r = sel({}, h)
    assert [i.url for i in r["pm"]] == [ok.url]


def test_drop_stale_keeps_recent_and_undated():
    from trendfeed.select import drop_stale
    items = [mk(1, days=20), mk(2, days=2), Item("ai", "A", "none", "https://x.com/none", None)]
    assert [i.title for i in drop_stale(items, NOW)] == ["제목 2", "none"]


def test_select_over_selects_candidates_for_llm_screen():
    from trendfeed.select import CANDIDATES
    assert CANDIDATES == {"ai": 12, "app_update": 8, "new_apps": 11, "adoption": 3, "pm": 5}


def test_app_update_count_is_three_to_five():
    """한국어 매체만 쓰면서 앱 새 기능 기사가 하루 2~6건이라 목표를 3~5로 낮췄다(2026-12-07)."""
    assert COUNTS["app_update"] == (3, 5)
    r = select_sections({"ai": [mk(i) for i in range(30)]}, History(), TODAY, now=NOW, over=True)
    assert len(r["ai"]) == 12
    assert len(sel({"ai": [mk(i) for i in range(30)]})["ai"]) == 8


def test_settle_marks_used_and_rejected_and_returns_leftover_to_pool():
    from trendfeed.select import settle
    h = History()
    used, rejected, left = mk(1), mk(2), mk(3, backfill=True)
    settle(h, {"ai": ([used], [rejected], [left])}, TODAY)
    assert h.shown == {card_id(used.url): "2026-12-06", card_id(rejected.url): "2026-12-06"}
    entry = h.pool[card_id(left.url)]
    assert entry["first_seen"] == "2026-12-06" and "backfill" not in entry["item"]["extra"]
    # 남은 글은 내일 다시 후보가 된다
    r = select_sections({}, h, TODAY, now=NOW)
    assert [i.url for i in r["ai"]] == [left.url]


def test_pool_entries_keep_summary_short():
    h = History()
    sel({"ai": [mk(i, source="Same") for i in range(2)] + [Item("ai", "Same", "t2", "https://x.com/l2",
                                                               NOW - timedelta(days=2), "나" * 600)]}, h)
    assert len(h.pool) == 1
    assert all(len(e["item"]["summary"]) <= 300 for e in h.pool.values())


def test_question_titles_rank_below_equal_fact_titles():
    q = Item("adoption", "A", "AI가 만든 결과를 그대로 믿고 계신가요?", "https://x.com/q", NOW - timedelta(hours=2))
    f = Item("adoption", "B", "운영자의 시간을 아끼는 AI 에이전트 1부", "https://x.com/f", NOW - timedelta(hours=30))
    r = select_sections({"adoption": [q, f]}, History(), TODAY, now=NOW)
    assert [i.url for i in r["adoption"]] == [f.url, q.url]


# ---------- 신규 앱: 앱스토어 순위 비교 순서 ----------

def store_app(n, order):
    return Item("new_apps", "App Store", f"앱 {n}", f"https://apps.apple.com/kr/app/id{n}", None, "",
                {"app_id": str(n), "order": order, "trend": "순위 새로 진입"})


def test_new_apps_count_is_up_to_seven():
    assert COUNTS["new_apps"] == (1, 7)


def test_new_apps_keep_trend_order_and_skip_pool():
    """신규 앱은 점수가 아니라 trending_apps가 정한 순서(order)를 따른다. 한 출처여도 7개까지 고른다.
    순위 비교 라벨은 그날만 맞으므로 남은 앱을 pool에 넣지 않고, pool의 신규 앱으로 보충하지도 않는다."""
    h = History()
    old = Item("new_apps", "Product Hunt", "Old", "https://ph.example/old", NOW, "옛 앱.")
    h.pool[card_id(old.url)] = {"item": old.to_dict(), "first_seen": "2026-12-05"}
    apps = [store_app(n, order) for n, order in [(5, 4), (1, 0), (9, 8), (3, 2), (2, 1), (4, 3),
                                                  (7, 6), (6, 5), (8, 7)]]
    r = sel({"new_apps": apps}, h)
    assert [i.extra["app_id"] for i in r["new_apps"]] == ["1", "2", "3", "4", "5", "6", "7"]
    assert list(h.pool) == [card_id(old.url)]
    r2 = sel({"new_apps": apps[:2]}, h)
    assert [i.extra["app_id"] for i in r2["new_apps"]] == ["1", "5"]  # Old로 보충하지 않는다


def test_settle_does_not_pool_new_apps_leftovers():
    from trendfeed.select import settle
    h = History()
    a, b = store_app(1, 0), store_app(2, 1)
    settle(h, {"new_apps": ([a], [], [b])}, TODAY)
    assert h.pool == {} and h.apps == {"appstore:1": TODAY.isoformat()}


# ---------- 신규 앱: 이유별 몫(새로 나온 앱 4 + 순위 진입·상승 3) ----------

def trend_app(n, order, trend):
    return Item("new_apps", "App Store", f"앱 {n}", f"https://apps.apple.com/kr/app/id{n}", None, "",
                {"app_id": str(n), "order": order, "trend": trend})


def quota_apps(n_new, n_move):
    """trending_apps 순서대로: 새로 나온 앱 n_new개 뒤에 순위 진입·상승 n_move개."""
    apps = [trend_app(i, i, "새로 나온 앱") for i in range(n_new)]
    for j in range(n_move):
        trend = "순위 새로 진입" if j % 2 == 0 else f"{20 + j}계단 상승"
        apps.append(trend_app(100 + j, n_new + j, trend))
    return apps


def ids(items):
    return [int(i.extra["app_id"]) for i in items]


def test_new_apps_quota_both_groups_full():
    r = sel({"new_apps": quota_apps(8, 6)})
    assert ids(r["new_apps"]) == [0, 1, 2, 3, 100, 101, 102]


def test_new_apps_quota_fills_with_new_releases_when_movers_short():
    r = sel({"new_apps": quota_apps(8, 1)})
    assert ids(r["new_apps"]) == [0, 1, 2, 3, 4, 5, 100]


def test_new_apps_quota_fills_with_movers_when_new_releases_short():
    r = sel({"new_apps": quota_apps(2, 8)})
    assert ids(r["new_apps"]) == [0, 1, 100, 101, 102, 103, 104]


def test_new_apps_quota_keeps_groups_in_order_when_trend_order_is_mixed():
    """order가 섞여 있어도 새로 나온 앱 묶음이 먼저, 묶음 안은 order 순서."""
    apps = [trend_app(100, 0, "순위 새로 진입"), trend_app(0, 1, "새로 나온 앱"),
            trend_app(101, 2, "15계단 상승"), trend_app(1, 3, "새로 나온 앱")]
    r = sel({"new_apps": apps})
    assert ids(r["new_apps"]) == [0, 1, 100, 101]


def test_new_apps_quota_over_selection_puts_spares_after_the_seven():
    """키가 있어 더 뽑을 때(over) 앞 7개는 몫대로, 남는 후보는 그 뒤에 붙는다."""
    r = select_sections({"new_apps": quota_apps(8, 6)}, History(), TODAY, now=NOW, over=True)
    got = ids(r["new_apps"])
    assert got[:7] == [0, 1, 2, 3, 100, 101, 102]
    assert len(got) == 11 and set(got[7:]) <= {4, 5, 6, 7, 103, 104, 105}


# ---------- 섹션 간 중복: 앞 섹션에서 고른 글은 뒤 섹션에서 고르지 않는다 ----------

def test_item_chosen_in_earlier_section_is_skipped_later():
    same_ai = Item("ai", "블로터", "카카오톡에 AI 에이전트 탑재", "https://x.com/same", NOW - timedelta(hours=1))
    same_app = Item("app_update", "블로터", "카카오톡에 AI 에이전트 탑재", "https://x.com/same", NOW - timedelta(hours=1))
    apps = [mk(i, section="app_update", days=2) for i in range(6)]
    h = History()
    r = sel({"ai": [same_ai], "app_update": [same_app, *apps]}, h)
    assert [i.url for i in r["ai"]] == ["https://x.com/same"]
    assert "https://x.com/same" not in [i.url for i in r["app_update"]]
    assert len(r["app_update"]) == COUNTS["app_update"][1]  # 한 장 모자라지 않게 다음 글로 채운다
    assert card_id("https://x.com/same") not in h.pool  # 이미 고른 글은 pool로 보내지 않는다


def test_pool_backfill_also_skips_items_chosen_in_earlier_section():
    h = History()
    dup = Item("pm", "서핏", "PM이 AI 에이전트로 일하는 법", "https://x.com/dup", NOW - timedelta(days=2))
    h.pool[card_id(dup.url)] = {"item": dup.to_dict(), "first_seen": "2026-12-05"}
    adoption = Item("adoption", "서핏", "PM이 AI 에이전트로 일하는 법", "https://x.com/dup", NOW - timedelta(days=2))
    r = sel({"adoption": [adoption]}, h)
    assert [i.url for i in r["adoption"]] == ["https://x.com/dup"]
    assert "pm" not in r


# ---------- 보충 출처(구글 뉴스 검색)는 블로그 사례보다 뒤 ----------

def test_supplement_items_rank_below_blog_posts():
    blog = Item("adoption", "토스 테크", "판단에만 집중하세요: 토스 타겟팅 모델 개발 자동화", "https://toss.tech/1",
                NOW - timedelta(days=5))
    news = Item("adoption", "코리아리포트", "NH농협은행, 기업뱅킹에 생성형 AI 도입", "https://news.google.com/a",
                NOW - timedelta(hours=2), extra={"supplement": True, "coverage": 3})
    r = sel({"adoption": [news, blog]})
    assert [i.url for i in r["adoption"]] == [blog.url, news.url]


def test_pool_backfill_skips_english_items_left_from_old_sources():
    """출처를 한국어로 바꾸기 전 pool에 남은 영어 글은 보충에 쓰지 않는다(12-07 재생성에서 9to5Mac 4장이 들어왔다)."""
    h = History()
    for n, title in enumerate(["HomeView is great, but its widgets have room for improvement",
                               "카카오톡, 친구탭 개편 업데이트"]):
        old = Item("app_update", "x", title, f"https://pool/{n}", NOW - timedelta(days=3))
        h.pool[card_id(old.url)] = {"item": old.to_dict(), "first_seen": "2026-12-05"}
    r = sel({}, h)
    assert [i.title for i in r["app_update"]] == ["카카오톡, 친구탭 개편 업데이트"]
