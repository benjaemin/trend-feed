import json

import pytest

from trendfeed.models import Card, DailyFeed
from trendfeed.publish import rebuild_index, write_feed


def feed(date, cards, sec="ai", title="AI 트렌드"):
    return DailyFeed(date, date + "T00:00:00Z", None,
                     [{"id": sec, "title": title, "cards": cards}] if cards else [])


def c(n, **kw):
    return Card(id=f"id{n}", section="ai", title=f"제목{n}", url=f"https://ex.com/{n}",
                source="출처", tags=["태그"], **kw)


def test_write_feed_rejects_invalid(tmp_path):
    bad = c(1)
    bad.url = "ftp://x"
    with pytest.raises(ValueError):
        write_feed(feed("2026-12-06", [bad]), tmp_path)
    assert not list(tmp_path.glob("*.json"))


def test_write_feed_overwrites(tmp_path):
    write_feed(feed("2026-12-06", [c(1)]), tmp_path)
    p = write_feed(feed("2026-12-06", [c(2)]), tmp_path)
    assert p.name == "2026-12-06.json"
    assert json.loads(p.read_text(encoding="utf-8"))["sections"][0]["cards"][0]["id"] == "id2"


def test_rebuild_index_lists_dates_desc_and_entries(tmp_path):
    write_feed(feed("2026-12-04", [c(1, summary=["첫줄", "<b>둘째</b>"], why="이유")]), tmp_path)
    write_feed(feed("2026-12-06", [c(2, points=["포인트"], lead="리드")]), tmp_path)
    (tmp_path / "notes.json").write_text("{}", encoding="utf-8")
    rebuild_index(tmp_path)
    dates = json.loads((tmp_path / "dates.json").read_text(encoding="utf-8"))
    assert dates == ["2026-12-06", "2026-12-04"]
    idx = json.loads((tmp_path / "index.json").read_text(encoding="utf-8"))
    assert [e["date"] for e in idx] == ["2026-12-06", "2026-12-04"]
    e = idx[1]
    assert set(e) == {"id", "date", "section", "title", "source", "tags", "text"}
    assert e["id"] == "id1" and e["section"] == "ai" and e["tags"] == ["태그"]
    assert e["text"] == "첫줄 둘째 이유"
    assert idx[0]["text"] == "리드 포인트"
    assert "제목2" in (tmp_path / "index.json").read_text(encoding="utf-8")  # ensure_ascii=False


# ---------- I3: 제목 하나가 하루 피드를 막지 않게 ----------

@pytest.mark.parametrize("raw,want", [
    ("Why &lt;think&gt; tags matter", "Why ‹think› tags matter"),
    ("AT&amp;amp;T joins the AI race", "AT&T joins the AI race"),
    ("&lt;p&gt;Hello &lt;b&gt;world&lt;/b&gt;&lt;/p&gt;", "Hello world"),
    ("<p>Plain <i>tags</i></p>", "Plain tags"),
    ("a < b and c > d", "a ‹ b and c › d"),
    ("Tom &amp;amp;amp; Jerry", "Tom & Jerry"),
])
def test_clean_text_reaches_plain_text(raw, want):
    from trendfeed.models import clean_text
    from trendfeed.schema import _MARKUP_RE
    got = clean_text(raw)
    assert got == want
    assert not _MARKUP_RE.search(got)


def test_write_feed_drops_only_the_invalid_card(tmp_path, capsys):
    bad = c(2)
    bad.title = "Why <think> tags matter"  # 정리를 거치지 않은 제목이 들어와도
    p = write_feed(feed("2026-12-06", [c(1), bad, c(3)]), tmp_path)
    d = json.loads(p.read_text(encoding="utf-8"))
    assert [x["id"] for x in d["sections"][0]["cards"]] == ["id1", "id3"]
    assert "id2" in capsys.readouterr().err


def test_write_feed_still_raises_on_structural_errors(tmp_path):
    with pytest.raises(ValueError):
        write_feed(feed("2026-12-6", [c(1)]), tmp_path)


def test_write_feed_clears_try_today_pointing_at_dropped_card(tmp_path):
    bad = c(2)
    bad.url = "ftp://x"
    f = feed("2026-12-06", [c(1), bad])
    f.try_today = {"name": "앱", "reason": "이유", "link": "https://ex.com/2", "card_id": "id2", "icon": None}
    d = json.loads(write_feed(f, tmp_path).read_text(encoding="utf-8"))
    assert d["try_today"] is None


def test_write_feed_clears_invalid_try_today(tmp_path):
    f = feed("2026-12-06", [c(1)])
    f.try_today = {"name": "", "reason": "이유", "link": "https://ex.com/1", "card_id": "id1", "icon": None}
    d = json.loads(write_feed(f, tmp_path).read_text(encoding="utf-8"))
    assert d["try_today"] is None


def test_rebuild_index_includes_reading_cards_with_learn_and_topic(tmp_path):
    r = Card(id="b-p-1", section="reading", title="PRD 쓰는 법", url="https://ex.com/prd", source="요즘IT",
             published="2024-11", kind="basic", track="기획", topic="PRD 작성법·구성요소", topic_no=2,
             topic_total=15, learn="PRD 구성요소와 항목")
    f = DailyFeed("2026-12-07", "2026-12-07T00:00:00Z", None,
                  [{"id": "reading", "title": "오늘의 읽을거리", "cards": [r]},
                   {"id": "ai", "title": "AI 트렌드", "cards": [c(1)]}])
    write_feed(f, tmp_path)
    rebuild_index(tmp_path)
    idx = json.loads((tmp_path / "index.json").read_text(encoding="utf-8"))
    e = next(x for x in idx if x["id"] == "b-p-1")
    assert e["section"] == "reading" and "PRD 구성요소와 항목" in e["text"] and "PRD 작성법" in e["text"]
