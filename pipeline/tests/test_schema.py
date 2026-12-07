import copy
import json
from datetime import datetime, timezone
from pathlib import Path

from trendfeed.models import Item, card_id, clean_text, SECTION_ORDER, SECTION_TITLES
from trendfeed.schema import validate_feed

FIXTURE = Path(__file__).parent / "fixtures" / "sample_feed.json"


def load():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_sample_feed_is_valid():
    assert validate_feed(load()) == []


def test_sample_feed_has_all_sections_and_try_today():
    d = load()
    assert [s["id"] for s in d["sections"]] == SECTION_ORDER
    assert d["try_today"] is not None
    assert all(s["title"] == SECTION_TITLES[s["id"]] for s in d["sections"])


def test_validate_flags_missing_title():
    d = load()
    del d["sections"][0]["cards"][0]["title"]
    errors = validate_feed(d)
    assert len(errors) == 1 and "title" in errors[0]


def test_validate_flags_wrong_section_order():
    d = load()
    s = d["sections"]
    s[0], s[1] = s[1], s[0]  # app_update before ai
    errors = validate_feed(d)
    assert any("sections" in e and "order" in e for e in errors)


def test_validate_allows_missing_sections():
    d = load()
    d["sections"] = [s for s in d["sections"] if s["id"] not in ("new_apps", "pm")]
    assert validate_feed(d) == []


def test_validate_flags_duplicate_and_unknown_section():
    d = load()
    d["sections"].append(copy.deepcopy(d["sections"][0]))
    assert any("sections" in e for e in validate_feed(d))
    d = load()
    d["sections"][0]["id"] = "bogus"
    assert any("sections" in e for e in validate_feed(d))


def test_validate_rejects_html_in_title():
    d = load()
    d["sections"][0]["cards"][0]["title"] = "<b>x</b>"
    errors = validate_feed(d)
    assert errors and any("title" in e for e in errors)


def test_validate_flags_bad_date_url_section_mismatch_dup_id():
    d = load()
    d["date"] = "2026/12/06"
    assert any("date" in e for e in validate_feed(d))
    d = load()
    d["sections"][0]["cards"][0]["url"] = "ftp://x"
    assert any("url" in e for e in validate_feed(d))
    d = load()
    d["sections"][0]["cards"][0]["section"] = "pm"
    assert any("section" in e for e in validate_feed(d))
    d = load()
    d["sections"][1]["cards"][0]["id"] = d["sections"][0]["cards"][0]["id"]
    assert any("id" in e for e in validate_feed(d))


def test_validate_try_today():
    d = load()
    d["try_today"] = None
    assert validate_feed(d) == []
    d["try_today"] = {"name": "x"}
    assert any("try_today" in e for e in validate_feed(d))


def test_validate_accepts_backfill_flag():
    d = load()
    d["sections"][0]["cards"][0]["backfill"] = True
    assert validate_feed(d) == []


def test_clean_text_strips_tags():
    assert clean_text("<p>A &amp; B</p>") == "A & B"


def test_card_id_stable():
    assert card_id("https://a.com/x") == card_id("https://a.com/x")
    assert len(card_id("https://a.com/x")) == 12


def test_item_roundtrip():
    it = Item("ai", "src", "t", "https://a.com", datetime(2026, 12, 5, 9, 0, tzinfo=timezone.utc), "s", {"k": 1})
    assert Item.from_dict(it.to_dict()) == it
    none = Item("ai", "src", "t", "https://a.com", None)
    assert Item.from_dict(json.loads(json.dumps(none.to_dict()))) == none
    assert json.loads(json.dumps(it.to_dict()))["published"] == it.published.isoformat()


def test_validate_trend_and_genre_are_optional_plain_strings():
    d = load()
    app = next(s for s in d["sections"] if s["id"] == "new_apps")["cards"][0]
    app["trend"], app["genre"] = "새로 나온 앱", "생산성"
    assert validate_feed(d) == []
    app["trend"] = 3
    app["genre"] = "<b>생산성</b>"
    errors = validate_feed(d)
    assert any("trend" in e for e in errors) and any("genre" in e for e in errors)


# ---------- 오늘의 읽을거리 ----------

def _reading(**over):
    card = {"id": "b-p-1", "section": "reading", "title": "PRD 쓰는 법", "url": "https://ex.com/prd",
            "source": "요즘IT", "published": "2024-11", "image": None, "tags": [],
            "kind": "basic", "track": "기획", "topic": "PRD 작성법·구성요소", "topic_no": 2, "topic_total": 15,
            "learn": "PRD 구성요소"}
    card.update(over)
    return {"id": "reading", "title": SECTION_TITLES["reading"], "cards": [card]}


def test_reading_section_goes_first_and_is_valid():
    d = load()
    d["sections"].insert(0, _reading())
    assert validate_feed(d) == []


def test_reading_section_after_ai_is_wrong_order():
    d = load()
    d["sections"].insert(1, _reading())
    assert any("order" in e for e in validate_feed(d))


def test_reading_card_fields_are_checked():
    d = load()
    d["sections"].insert(0, _reading(kind="quiz", track=None, topic="<b>x</b>"))
    errors = validate_feed(d)
    assert any("kind" in e for e in errors) and any("track" in e for e in errors)
    assert any("topic" in e for e in errors)
