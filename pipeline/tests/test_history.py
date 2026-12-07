from datetime import date, datetime, timezone

from trendfeed.history import History, app_key
from trendfeed.models import Item


def test_history_roundtrip(tmp_path):
    h = History(shown={"a": "2026-12-01"}, apps={"mira": "2026-12-01"},
                appstore_prev_ids=["1", "2"],
                pool={"x": {"item": {"title": "한글"}, "first_seen": "2026-12-02"}})
    p = tmp_path / "sub" / "h.json"
    h.save(p)
    assert History.load(p) == h


def test_history_load_missing_returns_empty(tmp_path):
    assert History.load(tmp_path / "none.json") == History()


def _entry(pub, first):
    it = Item("ai", "A", "t", "https://x.com/" + str(pub), pub and datetime.fromisoformat(pub))
    return {"item": it.to_dict(), "first_seen": first}


def test_prune_removes_old_entries():
    h = History(
        shown={"old": "2026-09-01", "new": "2026-12-01"},
        apps={"old": "2026-09-01", "new": "2026-12-01"},
        pool={"keep": _entry("2026-12-01T00:00:00+00:00", "2026-12-02"),
              "drop": _entry("2026-11-01T00:00:00+00:00", "2026-11-02"),
              "nopub_keep": _entry(None, "2026-12-01"),
              "nopub_drop": _entry(None, "2026-11-10")})
    h.prune(date(2026, 12, 6))
    assert set(h.pool) == {"keep", "nopub_keep"}
    assert set(h.shown) == {"new"} and set(h.apps) == {"new"}


def test_app_key_normalizes_titles():
    mk = lambda t, **e: Item("new_apps", "PH", t, "u", None, extra=e)
    assert app_key(mk("Mira - 일정 정리 앱")) == "mira"
    assert app_key(mk("Notion Calendar: plan")) == "notioncalendar"
    assert app_key(mk("Foo — bar")) == "foo"
    assert app_key(mk("Whatever", app_id="123")) == "appstore:123"


def test_app_key_falls_back_to_url():
    mk = lambda t, u: Item("new_apps", "PH", t, u, None)
    k = app_key(mk("🔥🔥", "https://Ex.com/a/"))
    assert k.startswith("url:") and k != "url:"
    assert app_key(mk("🔥", "https://ex.com/b")) != app_key(mk("🔥", "https://ex.com/c"))


def test_prune_skips_corrupt_dates():
    good = _entry("2026-12-01T00:00:00+00:00", "2026-12-02")
    bad_first = {"item": good["item"], "first_seen": "not-a-date"}
    bad_pub = {"item": {**good["item"], "published": "garbage"}, "first_seen": "2026-12-02"}
    h = History(shown={"bad": "xx", "ok": "2026-12-01"}, apps={"bad": "", "ok": "2026-12-01"},
                pool={"good": good, "bf": bad_first, "bp": bad_pub})
    h.prune(date(2026, 12, 6))
    assert set(h.pool) == {"good"}
    assert set(h.shown) == {"ok"} and set(h.apps) == {"ok"}


def test_history_saves_compact_and_keeps_appstore_baseline(tmp_path):
    h = History(appstore_prev_ids=["1"], appstore_prev_date="2026-12-05", appstore_base_ids=["0"])
    p = tmp_path / "h.json"
    h.save(p)
    text = p.read_text(encoding="utf-8")
    assert "\n" not in text and ": " not in text  # 매일 커밋되니 들여쓰기 없이(M6)
    assert History.load(p) == h


def test_appstore_baseline_survives_same_day_rerun():
    h = History(appstore_prev_ids=["a"])
    d = date(2026, 12, 6)
    assert h.appstore_baseline(d) == ["a"]
    h.set_appstore(d, ["a", "b"])
    assert h.appstore_baseline(d) == ["a"]           # 같은 날 재실행: 어제 기준선 그대로
    h.set_appstore(d, ["a", "b", "c"])
    assert h.appstore_baseline(d) == ["a"]
    assert h.appstore_baseline(date(2026, 12, 7)) == ["a", "b", "c"]


def test_forget_day_drops_only_todays_marks():
    h = History(shown={"x": "2026-12-06", "y": "2026-12-05"}, apps={"m": "2026-12-06", "n": "2026-12-01"})
    h.forget_day(date(2026, 12, 6))
    assert h.shown == {"y": "2026-12-05"} and h.apps == {"n": "2026-12-01"}
