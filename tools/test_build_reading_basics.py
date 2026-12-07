import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_reading_basics as b  # noqa: E402


def e(track, no, title, url=None, verified=True, topic=None):
    return {"track": track, "topic_no": no, "topic": topic or f"{track} 주제 {no}", "title": title,
            "source": "출처", "author": "", "url": url or f"https://ex.com/{track}/{no}/{title}",
            "published": "2025-01", "learn": f"이 글에서 알게 되는 것: {title} 내용", "why": "", "verified": verified}


def test_rotates_tracks_and_takes_first_candidate_per_topic_first():
    plan = [e("기획", 1, "p1a"), e("기획", 1, "p1b"), e("기획", 2, "p2a")]
    ai = [e("AI", 1, "a1a"), e("AI", 3, "a3a"), e("AI", 3, "a3b")]
    dev = [e("개발", 1, "d1a")]
    out = b.build(plan + ai + dev)
    assert [x["title"] for x in out] == ["p1a", "a1a", "d1a", "p2a", "a3a", "p1b", "a3b"]


def test_keeps_only_verified_and_strips_learn_prefix():
    out = b.build([e("기획", 1, "ok"), e("기획", 2, "bad", verified=False)])
    assert [x["title"] for x in out] == ["ok"]
    assert out[0]["learn"] == "ok 내용"
    assert set(out[0]) == {"id", "track", "topic_no", "topic", "title", "source", "url", "published", "learn"}


def test_duplicate_url_is_used_once_and_topic_falls_to_next_candidate():
    same = "https://ex.com/qa"
    plan = [e("기획", 1, "p1a"), e("기획", 2, "qa-plan", url=same), e("기획", 2, "p2b")]
    dev = [e("개발", 1, "qa-dev", url=same)]
    out = b.build(plan + dev)
    titles = [x["title"] for x in out]
    # 개발 1번이 먼저 같은 글을 쓰면 기획 2번은 다음 후보로 넘어간다
    assert titles.count("qa-plan") + titles.count("qa-dev") == 1
    assert "p2b" in titles
    assert len({x["url"] for x in out}) == len(out)


def test_ids_are_stable_and_unique():
    rows = [e("기획", 1, "p1a"), e("AI", 1, "a1a"), e("개발", 1, "d1a")]
    a, c = b.build(rows), b.build(list(reversed(rows)))
    assert {x["url"]: x["id"] for x in a} == {x["url"]: x["id"] for x in c}
    assert all(x["id"].startswith(("b-p-", "b-a-", "b-d-")) for x in a)
    assert len({x["id"] for x in a}) == 3


def test_topics_lists_each_track_in_topic_order_with_short_labels():
    out = b.build([e("기획", 2, "p2", topic="PRD 작성법·구성요소"), e("기획", 1, "p1", topic="기획 전체 흐름"),
                   e("AI", 5, "a5", topic="RAG: 임베딩, 벡터DB, 청킹, 리랭킹")])
    t = b.topics(out)
    assert [x["topic"] for x in t["기획"]] == ["기획 전체 흐름", "PRD 작성법·구성요소"]
    assert [x["short"] for x in t["기획"]] == ["전체 흐름", "PRD"]
    assert t["AI"] == [{"no": 5, "topic": "RAG: 임베딩, 벡터DB, 청킹, 리랭킹", "short": "RAG"}]
    assert t["개발"] == []


def test_main_writes_both_files(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "reading-plan.json").write_text(json.dumps([e("기획", 1, "p1")], ensure_ascii=False), encoding="utf-8")
    (src / "reading-ai.json").write_text(json.dumps([e("AI", 1, "a1")], ensure_ascii=False), encoding="utf-8")
    (src / "reading-dev.json").write_text("[]", encoding="utf-8")
    basics, topics = tmp_path / "basics.json", tmp_path / "topics.json"
    assert b.main(["--src", str(src), "--basics", str(basics), "--topics", str(topics)]) == 0
    assert [x["title"] for x in json.loads(basics.read_text(encoding="utf-8"))] == ["p1", "a1"]
    assert set(json.loads(topics.read_text(encoding="utf-8"))) == {"기획", "AI", "개발"}


def test_real_candidates_build_cleanly():
    """저장소의 실제 후보 파일로 만들면 기획 → AI → 개발 순서로 시작하고 주소가 겹치지 않는다."""
    out = b.build(b.load(b.SRC))
    assert [x["track"] for x in out[:3]] == ["기획", "AI", "개발"]
    assert out[0]["topic_no"] == 1 and out[1]["topic_no"] == 1
    assert len({x["url"] for x in out}) == len(out)
