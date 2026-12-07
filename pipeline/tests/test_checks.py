from datetime import date, datetime, timezone

from trendfeed import checks as C
from trendfeed.history import History
from trendfeed.models import Item

D = date(2026, 12, 7)


def basics(n):
    return [{"id": f"b-{i}", "track": "기획", "topic": "t", "topic_no": 1} for i in range(n)]


# ---------- 1. 기초 목록 재고 ----------

def test_basics_stock_alerts_only_when_low():
    h = History(reading_shown={"b-0": "2026-12-01"})
    assert C.basics_left(basics(20), h) == 19
    assert C.basics_alert(basics(20), h) is None
    assert C.basics_alert(basics(15), h) == "기초 읽을거리 14일치 남음"
    h.reading_shown = {f"b-{i}": "2026-12-01" for i in range(3)}
    assert C.basics_alert(basics(3), h) == "기초 목록 소진, 새 글만 나가는 중"


# ---------- 2. 출처 상태 ----------

def test_source_streak_counts_consecutive_failed_days_and_resets_on_success():
    h = History()
    for d in (date(2026, 12, 5), date(2026, 12, 6)):
        C.update_source_health(h, [{"name": "긱뉴스", "error": "403"}, {"name": "AI타임스", "error": None}], d)
    assert C.source_alerts(h) == []
    C.update_source_health(h, [{"name": "긱뉴스", "error": "403"}], D)
    assert C.source_alerts(h) == ["출처 실패 3일째: 긱뉴스"]
    C.update_source_health(h, [{"name": "긱뉴스", "error": None}], date(2026, 12, 8))
    assert h.source_fail == {} and C.source_alerts(h) == []


def test_source_streak_same_day_rerun_does_not_double_count():
    h = History()
    for d in (date(2026, 12, 5), date(2026, 12, 6), D, D, D):
        C.update_source_health(h, [{"name": "블로터", "error": "x"}], d)
    assert h.source_fail["블로터"]["streak"] == 3


def test_source_failing_in_one_section_counts_as_failed():
    """같은 이름의 출처(서핏 ai·pm)가 한쪽에서라도 실패하면 그날은 실패다."""
    h = History()
    for d in (date(2026, 12, 5), date(2026, 12, 6), D):
        C.update_source_health(h, [{"name": "서핏", "error": None}, {"name": "서핏", "error": "timeout"}], d)
    assert C.source_alerts(h) == ["출처 실패 3일째: 서핏"]


def test_source_streak_survives_save_load(tmp_path):
    h = History()
    C.update_source_health(h, [{"name": "X", "error": "e"}], D)
    h.save(tmp_path / "h.json")
    assert History.load(tmp_path / "h.json").source_fail == {"X": {"streak": 1, "date": "2026-12-07"}}


# ---------- 3. 새 용어 후보 ----------

GLOSSARY = [{"term": "MCP", "aliases": ["모델 컨텍스트 프로토콜"]}, {"term": "RAG", "aliases": []},
            {"term": "바이브 코딩", "aliases": ["바이브코딩"]}]


def it(title, summary="", url=None):
    return Item("ai", "src", title, url or f"https://ex.com/{abs(hash(title + summary))}",
                datetime(2026, 12, 7, tzinfo=timezone.utc), summary)


def test_candidate_extraction_acronyms_and_quoted_korean():
    got = C.candidates(it("구글, A2A·MCP 지원… 'GEO' 대응 ‘에이전틱 커머스’ 공개", "SEO 다음은 GEO다. AI가 \"제로클릭\" 시대를"))
    assert {"A2A", "MCP", "GEO", "SEO", "에이전틱 커머스", "제로클릭"} <= got
    assert "AI" not in got  # 불용어
    long_quote = C.candidates(it("\"AI 답변에 쓰인 뉴스, 사용량 따라 대가 매겨야\""))
    assert not any("사용량" in c for c in long_quote)  # 긴 인용문(발언)은 낱말이 아니다


def test_term_candidates_need_two_items_in_seven_days_and_alert_once():
    h = History()
    day1 = {"ai": [it("A2A 프로토콜 확산"), it("MCP와 RAG")]}
    C.update_term_candidates(h, day1, date(2026, 12, 5))
    assert C.term_alerts(h, GLOSSARY, date(2026, 12, 5)) == []  # A2A는 아직 1건
    day2 = {"pm": [it("A2A로 에이전트 연결"), it("'바이브코딩' 다음은 GEO"), it("GEO 가이드")]}
    C.update_term_candidates(h, day2, D)
    assert C.term_alerts(h, GLOSSARY, D) == ["새 용어 후보: A2A, GEO"]  # MCP·RAG·바이브코딩은 사전에 있다
    C.update_term_candidates(h, {"ai": [it("A2A 또"), it("GEO 또")]}, date(2026, 12, 8))
    assert C.term_alerts(h, GLOSSARY, date(2026, 12, 8)) == []  # 한 번만 알린다


def test_term_alert_same_day_rerun_repeats_and_old_days_drop():
    h = History()
    day = {"ai": [it("A2A 하나"), it("A2A 둘")]}
    C.update_term_candidates(h, day, D)
    assert C.term_alerts(h, GLOSSARY, D) == ["새 용어 후보: A2A"]
    h.forget_day(D)
    C.update_term_candidates(h, day, D)
    assert C.term_alerts(h, GLOSSARY, D) == ["새 용어 후보: A2A"]
    h2 = History()
    C.update_term_candidates(h2, {"ai": [it("ZXQ 하나")]}, date(2026, 11, 20))
    C.update_term_candidates(h2, {"ai": [it("ZXQ 둘")]}, D)
    assert C.term_alerts(h2, GLOSSARY, D) == []  # 7일 밖의 1건은 세지 않는다
    assert "2026-11-20" not in str(h2.term_seen)


def test_term_alerts_top_five():
    h = History()
    words = ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF"]
    items = [it(f"{w} 소식 {n}") for w in words for n in range(2)] + [it("FFF 셋째")]
    C.update_term_candidates(h, {"ai": items}, D)
    assert C.term_alerts(h, GLOSSARY, D) == ["새 용어 후보: FFF, AAA, BBB, CCC, DDD"]


def test_run_checks_collects_all_lines(tmp_path):
    h = History(reading_shown={"b-0": "2026-12-01"})
    for d in (date(2026, 12, 5), date(2026, 12, 6)):
        C.update_source_health(h, [{"name": "긱뉴스", "error": "403"}], d)
    lines = C.run_checks(h, {"ai": [it("A2A 하나"), it("A2A 둘")]}, [{"name": "긱뉴스", "error": "403"}], D,
                         basics=basics(5), glossary=GLOSSARY)
    assert lines == ["기초 읽을거리 4일치 남음", "출처 실패 3일째: 긱뉴스", "새 용어 후보: A2A"]
    assert C.run_checks(History(), {}, [], D, basics=basics(30), glossary=GLOSSARY) == []


def test_brand_names_and_quoted_product_versions_are_not_candidates():
    got = C.candidates(it("NAVER·KAKAO, '제미나이 4 네온' 공개… ‘바이브 디자인’ 뜬다"))
    assert got == {"바이브 디자인"}
