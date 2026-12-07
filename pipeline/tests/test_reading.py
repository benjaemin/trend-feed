from datetime import date, datetime, timezone

import pytest

from trendfeed import reading as R
from trendfeed.history import History
from trendfeed.models import Item, card_id

D1, D2 = date(2026, 12, 7), date(2026, 12, 8)


def basic(i, track="기획", no=1, topic=None):
    return {"id": f"b-{i}", "track": track, "topic_no": no, "topic": topic or f"{track} 주제 {no}",
            "title": f"기초 글 {i}", "source": "요즘IT", "url": f"https://ex.com/b/{i}",
            "published": "2024-01", "learn": f"알게 되는 것 {i}"}


BASICS = [basic(1, "기획", 1), basic(2, "AI", 1), basic(3, "개발", 1), basic(4, "기획", 2)]

TOPICS = [
    {"track": "기획", "topic": "PRD 작성법·구성요소", "keywords": ["PRD", "제품 요구사항"]},
    {"track": "AI", "topic": "LLM 기본", "keywords": ["LLM", "토큰"]},
    {"track": "AI", "topic": "RAG", "keywords": ["RAG", "임베딩", "벡터DB"]},
    {"track": "AI", "topic": "에이전트", "keywords": ["에이전트"]},
    {"track": "개발", "topic": "API", "keywords": ["API"]},
]


def item(title, section="pm", source="요즘IT", url=None, pub="2026-12-07T01:00:00+00:00", summary="", **extra):
    return Item(section, source, title, url or f"https://ex.com/{abs(hash(title))}",
                datetime.fromisoformat(pub) if pub else None, summary, dict(extra))


# ---------- 기초 ----------

def test_basic_rotation_takes_first_not_shown():
    h = History()
    assert R.pick_basic(BASICS, h, D1)["id"] == "b-1"
    h.reading_shown = {"b-1": "2026-12-06", "b-2": "2026-12-06"}
    assert R.pick_basic(BASICS, h, D1)["id"] == "b-3"


def test_basic_same_day_rerun_is_stable():
    h = History()
    pick = R.pick_reading({}, {}, h, D1, basics=BASICS, topics=TOPICS)
    R.settle_reading(h, pick, D1)
    assert h.reading_shown == {"b-1": "2026-12-07"}
    h.forget_day(D1)  # 같은 날 재실행
    again = R.pick_reading({}, {}, h, D1, basics=BASICS, topics=TOPICS)
    assert again.basic["id"] == "b-1"
    R.settle_reading(h, again, D1)
    nxt = R.pick_reading({}, {}, h, D2, basics=BASICS, topics=TOPICS)
    assert nxt.basic["id"] == "b-2"


def test_basic_exhausted_gives_none_and_card_list_skips_it():
    h = History(reading_shown={b["id"]: "2026-12-01" for b in BASICS})
    assert R.pick_basic(BASICS, h, D1) is None
    pick = R.pick_reading({}, {}, h, D1, basics=BASICS, topics=TOPICS)
    assert pick.cards == []


def test_reading_shown_survives_prune():
    h = History(reading_shown={"b-1": "2025-01-01"})
    h.prune(D1)
    assert h.reading_shown == {"b-1": "2025-01-01"}  # 오래돼도 다시 보여 주지 않는다


def test_basic_card_fields_and_progress():
    meta = R.topic_meta(BASICS)
    c = R.basic_card(BASICS[3], meta).to_dict()
    assert c["section"] == "reading" and c["kind"] == "basic" and c["id"] == "b-4"
    assert (c["track"], c["topic"], c["learn"]) == ("기획", "기획 주제 2", "알게 되는 것 4")
    assert (c["topic_no"], c["topic_total"]) == (2, 2)
    assert c["image"] is None and c["tags"] == []


# ---------- 새 글: 설명형 판별 ----------

@pytest.mark.parametrize("title", [
    "RAG란 무엇인가? 기획자를 위한 쉬운 설명",
    "PRD 작성법: 처음 쓰는 사람을 위한 가이드",
    "LLM 토큰 개념 한 번에 정리",
    "API 기초부터 차근차근",
    "에이전트 설계 실전 노하우",
    "PM을 위한 RAG 101",
    "벡터DB 이해하기",
    "AI 에이전트 만드는 법",
])
def test_explainer_titles(title):
    assert R.is_explainer(title)


@pytest.mark.parametrize("title", [
    "오픈AI, 새 LLM 공개",
    "RAG 논란 확산",  # '란'이 '논란'의 끝
    "에이전트 시장 혼란",
    "카카오, 에이전트 출시",
])
def test_not_explainer_titles(title):
    assert not R.is_explainer(title)


@pytest.mark.parametrize("it", [
    item("뤼튼, 시리즈 B 투자 유치… 에이전트 가이드 공개"),
    item("정부, AI 에이전트 활용 가이드라인 발표"),
    item("[속보] LLM 정리"),
    item("주간 AI 뉴스 정리: LLM·에이전트"),
    item("RAG 기초 가이드", supplement=True),  # 구글 뉴스 보충(뉴스 검색)
    item("앱 소개: RAG 가이드", section="new_apps"),
])
def test_excluded_news_investment_policy(it):
    assert R.classify(it, TOPICS) is None


def test_classify_picks_best_scoring_topic():
    c = R.classify(item("RAG 입문: 임베딩과 벡터DB 이해하기"), TOPICS)
    assert (c["track"], c["topic"]) == ("AI", "RAG")
    assert R.classify(item("맛있는 커피 내리는 법"), TOPICS) is None  # 설명형이지만 주제가 없다


def test_classify_uses_english_word_boundary():
    assert R.classify(item("RAGE 게임 공략 가이드"), TOPICS) is None
    assert R.classify(item("Rapid 개발 가이드"), TOPICS) is None


# ---------- 새 글: 고르기 ----------

def test_fresh_prefers_least_shown_topic_then_newest():
    llm_old = item("LLM 토큰 기초", pub="2026-12-06T01:00:00+00:00")
    rag = item("RAG 입문 가이드", pub="2026-12-05T01:00:00+00:00")
    llm_new = item("LLM 개념 정리", pub="2026-12-07T05:00:00+00:00")
    h = History(reading_fresh={"x": {"date": "2026-12-01", "topic": "LLM 기본"}})
    pick = R.pick_reading({"ai": [llm_old, rag, llm_new]}, {}, h, D1, basics=[], topics=TOPICS)
    assert pick.fresh[0] is rag
    h2 = History()
    pick2 = R.pick_reading({"ai": [llm_old, llm_new]}, {}, h2, D1, basics=[], topics=TOPICS)
    assert pick2.fresh[0] is llm_new  # 동점이면 최신


def test_topic_counts_include_shown_basics():
    rag = item("RAG 입문 가이드")
    prd = item("PRD 작성법 가이드")
    b = [basic(9, "기획", 2, topic="PRD 작성법·구성요소")]
    h = History(reading_shown={"b-9": "2026-12-01"})
    pick = R.pick_reading({"pm": [prd], "ai": [rag]}, {}, h, D1, basics=b, topics=TOPICS)
    assert pick.fresh[0] is rag


def test_fresh_excludes_items_chosen_in_other_sections_and_shown():
    a = item("RAG 입문 가이드", url="https://ex.com/a")
    b = item("PRD 작성법 가이드", url="https://ex.com/b")
    c = item("API 기초 가이드", url="https://ex.com/c")
    h = History(shown={card_id(c.url): "2026-12-05"})
    pick = R.pick_reading({"ai": [a], "pm": [b, c]}, {"ai": [a]}, h, D1, basics=[], topics=TOPICS)
    assert pick.fresh[0] is b
    none = R.pick_reading({"ai": [a]}, {"ai": [a]}, History(), D1, basics=[], topics=TOPICS)
    assert none.fresh is None and none.cards == []


def test_fresh_card_and_settle_marks_shown():
    a = item("RAG 입문 가이드", url="https://ex.com/a", source="토스 테크")
    h = History()
    pick = R.pick_reading({"adoption": [a]}, {}, h, D1, basics=BASICS, topics=TOPICS)
    basic_c, fresh_c = [c.to_dict() for c in pick.cards]
    assert basic_c["kind"] == "basic"
    assert fresh_c["kind"] == "fresh" and fresh_c["section"] == "reading"
    assert fresh_c["id"] == card_id(a.url) and fresh_c["url"] == a.url and fresh_c["source"] == "토스 테크"
    assert (fresh_c["track"], fresh_c["topic"]) == ("AI", "RAG")
    assert fresh_c["published"] == a.published.isoformat()
    R.settle_reading(h, pick, D1)
    assert h.shown[card_id(a.url)] == "2026-12-07"
    assert h.reading_fresh[card_id(a.url)] == {"date": "2026-12-07", "topic": "RAG"}
    h.forget_day(D1)
    assert h.reading_fresh == {}


def test_history_round_trip(tmp_path):
    p = tmp_path / "h.json"
    History(reading_shown={"b-1": "2026-12-07"},
            reading_fresh={"abc": {"date": "2026-12-07", "topic": "RAG"}}).save(p)
    h = History.load(p)
    assert h.reading_shown == {"b-1": "2026-12-07"}
    assert h.reading_fresh == {"abc": {"date": "2026-12-07", "topic": "RAG"}}


def test_real_data_files_load():
    basics, topics = R.load_basics(), R.load_topics()
    assert basics and topics
    names = {(t["track"], t["topic"]) for t in topics}
    # 새 글 주제 사전의 주제 이름은 기초 목록 주제와 같다(공부 탭 '거친 주제'를 함께 센다)
    assert {(b["track"], b["topic"]) for b in basics} <= names
