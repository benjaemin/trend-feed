from pathlib import Path

from trendfeed import extract
from trendfeed.extract import (
    app_one_liner, blocks_from_text, changed_sentence, clean_title, company_from, extract_blocks,
    news_summary, pm_points, split_sentences, story_fields,
)

FIX = Path(__file__).parent / "fixtures"
ARTICLE = (FIX / "article_ko.html").read_text(encoding="utf-8")


def _texts(blocks):
    return " ".join(t for _, t in blocks)


def test_extract_blocks_keeps_body_drops_chrome():
    blocks = extract_blocks(ARTICLE)
    text = _texts(blocks)
    assert "카나나" in text and "순차 적용" in text
    assert "관련기사" not in text and "개인정보처리방침" not in text and "로그인" not in text


def test_extract_blocks_fallback_without_trafilatura(monkeypatch):
    monkeypatch.setattr(extract, "_from_trafilatura", lambda html: None)
    blocks = extract_blocks(ARTICLE)
    text = _texts(blocks)
    assert "카나나" in text and "관련기사" not in text and "개인정보처리방침" not in text
    assert ("title", "카카오톡, 대화 요약 기능 추가") in blocks


def test_extract_blocks_empty():
    assert extract_blocks("") == []
    assert blocks_from_text("") == []
    assert blocks_from_text("<p>요약 글</p>") == [("p", "요약 글")]


def test_split_sentences_korean_endings_not_decimals():
    s = split_sentences("매출은 2.1조 원이다. 이익률은 7.5%였다. 좋아요. 미국(U.S.) 시장도 본다.")
    assert s == ["매출은 2.1조 원이다.", "이익률은 7.5%였다.", "좋아요.", "미국(U.S.) 시장도 본다."]


def test_split_sentences_after_quote_and_question():
    s = split_sentences('그는 "좋다"고 말했다. 왜 그럴까? 답은 이렇다.')
    assert s == ['그는 "좋다"고 말했다.', "왜 그럴까?", "답은 이렇다."]


def test_news_summary_lead_sentences_without_noise():
    blocks = [
        ("p", "김테스트 기자 test@example.com 입력 2026.12.07 10:00"),
        ("p", "[사진=카카오] 카카오톡 대화 요약 화면"),
        ("p", "카카오는 카카오톡에 AI 대화 요약 기능을 추가했다고 7일 밝혔다. 읽지 않은 메시지가 많은 방에서 핵심만 볼 수 있다."),
        ("p", "요약은 카카오의 자체 언어모델 카나나가 만든다."),
        ("p", "ⓒ 테스트뉴스. 무단 전재 및 재배포 금지"),
    ]
    out = news_summary(blocks, title="카카오톡, 대화 요약 기능 추가")
    assert out[0].startswith("카카오는 카카오톡에")
    assert len(out) == 3
    assert sum(map(len, out)) <= 250
    assert not any("기자" in s or "ⓒ" in s or "사진" in s for s in out)


def test_news_summary_stops_at_topic_shift_and_char_cap():
    blocks = [("p", "가나다라 회사가 새 기능을 내놨다고 밝혔다. 한편 이 회사의 매출은 늘었다.")]
    assert news_summary(blocks) == ["가나다라 회사가 새 기능을 내놨다고 밝혔다."]
    longs = " ".join(ch * 100 + "다." for ch in "가나라")
    out = news_summary([("p", longs)], max_chars=250)
    assert len(out) == 2


def test_news_summary_strips_leading_tags_and_prefix():
    blocks = [("quote", "요약: 결제 오류 대응을 자동화했어요."), ("p", "[서울=테스트] 토스가 새 기능을 추가했다고 밝혔다.")]
    assert news_summary(blocks) == ["토스가 새 기능을 추가했다고 밝혔다."]


def test_news_summary_from_fixture():
    out = news_summary(extract_blocks(ARTICLE), title="카카오톡, 대화 요약 기능 추가")
    assert out and out[0].startswith("카카오는 카카오톡에 AI 대화 요약 기능을")
    assert all("2.1조" not in s for s in out)


def test_changed_sentence_prefers_feature_words_and_excludes_summary():
    blocks = extract_blocks(ARTICLE)
    summ = news_summary(blocks, title="카카오톡, 대화 요약 기능 추가", n=2)
    got = changed_sentence(blocks, exclude=summ)
    assert got and got not in summ
    assert "기능" in got or "적용" in got


def test_changed_sentence_none_when_no_feature_words():
    assert changed_sentence([("p", "오늘 날씨가 매우 맑고 따뜻했다고 전했다.")]) is None


def test_story_fields_picks_by_cue_words():
    blocks = [
        ("p", "안녕하세요, 결제 플랫폼 팀의 개발자입니다."),
        ("p", "이 글에서는 LLM 에이전트로 결제 오류 대응을 자동화한 경험을 공유합니다."),
        ("p", "그동안 오류 원인을 찾으려면 로그를 수작업으로 뒤져야 해서 시간이 오래 걸렸습니다."),
        ("p", "그래서 사내 문서를 임베딩해 검색하는 RAG 파이프라인을 구축했습니다."),
        ("p", "그 결과 오류 대응 시간이 평균 40% 단축됐습니다."),
    ]
    f = story_fields(blocks)
    assert f["lead"].startswith("이 글에서는 LLM 에이전트로")
    assert "수작업" in f["problem"]
    assert "RAG" in f["tech"]
    assert "40%" in f["result"]


def test_story_fields_leaves_blank_instead_of_guessing():
    blocks = [("p", "이 글에서는 AI 에이전트를 만든 과정을 소개합니다."), ("p", "자세한 이야기는 다음 편에서 이어집니다.")]
    f = story_fields(blocks)
    assert f["lead"]
    assert f["problem"] is None and f["result"] is None


def test_story_fields_empty_blocks():
    assert story_fields([]) == {"lead": None, "problem": None, "tech": None, "result": None}


def test_company_from_source_and_google_news_title():
    assert company_from("토스 테크") == "토스"
    assert company_from("카카오페이 테크") == "카카오페이"
    assert company_from("LINE 기술블로그") == "LINE"
    assert company_from("뱅크샐러드") == "뱅크샐러드"
    assert company_from("조선비즈", "현대차, 공장에 AI 비전 검사 도입", via="adoption_news") == "현대차"


def test_pm_points_prefers_list_then_heads_then_sentences():
    listed = [("p", "서론 문장입니다."), ("item", "문제를 먼저 정의한다"), ("item", "지표로 우선순위를 정한다"),
              ("item", "작게 실험하고 배운다"), ("item", "넷째 항목은 버린다")]
    assert pm_points(listed) == ["문제를 먼저 정의한다", "지표로 우선순위를 정한다", "작게 실험하고 배운다"]
    heads = [("head", "들어가며"), ("head", "요구사항을 문서로 남기기"), ("p", "본문입니다."),
             ("head", "개발자와 같이 범위 정하기")]
    assert pm_points(heads) == ["요구사항을 문서로 남기기", "개발자와 같이 범위 정하기"]
    sents = [("p", "기획자는 매일 결정을 내린다고 생각합니다. 핵심은 결정의 기준을 먼저 세우는 것입니다. "
                   "그래서 저는 지표를 먼저 정해야 한다고 봅니다. 오늘은 날씨가 좋았습니다.")]
    out = pm_points(sents)
    assert "핵심은 결정의 기준을 먼저 세우는 것입니다." in out and len(out) == 3


def test_app_one_liner_strips_decoration():
    desc = "(NEW) ★ 출시 기념 이벤트 진행 중! 🎉\n✨ 사진 한 장으로 오늘 먹은 음식의 칼로리와 영양소를 알려 주는 식단 기록 앱입니다. 매일 써 보세요."
    got = app_one_liner(desc)
    assert got.startswith("사진 한 장으로")
    assert "★" not in got and "✨" not in got and "NEW" not in got
    assert len(got) <= 61


def test_app_one_liner_cuts_at_word_boundary():
    desc = "가계부 " + "자동 분류와 예산 알림으로 돈 관리를 쉽게 도와주는 똑똑한 가계부 서비스로 " * 3 + "입니다."
    got = app_one_liner(desc)
    assert got.endswith("…") and len(got) <= 61
    assert not got[:-1].endswith(" ")
    assert desc.startswith(got[:-1])


def test_app_one_liner_none():
    assert app_one_liner("") is None
    assert app_one_liner("Hello world app for everyone") is None


def test_clean_title():
    assert clean_title("[단독] 네이버, AI 쇼핑 에이전트 출시") == "네이버, AI 쇼핑 에이전트 출시"
    assert clean_title("[인터뷰][현장] 토스 PO가 말하는 실험") == "토스 PO가 말하는 실험"
    assert clean_title("카카오, 새 기능 [영상]") == "카카오, 새 기능"
    assert clean_title("[공지]") == "[공지]"


BLOG = """<html><body><nav><h2>메뉴 제목</h2></nav><article><h1>글 제목</h1>
<p>안녕하세요, 오늘은 기획자가 고객 현장에서 일하는 방식을 정리해 보려고 합니다. 길게 쓰는 첫 문단입니다.</p>
<h3>왜 엔지니어만으로는 부족해졌나</h3>
<p>고객의 문제를 찾고 일하는 방식을 바꾸는 일이 더 중요해졌습니다. 두 번째 문단도 충분히 깁니다.</p>
<h4>첫째, 무엇을 바꿀지 정합니다</h4>
<p>바꿀 업무를 먼저 고르고 범위를 정합니다. 세 번째 문단은 이렇게 끝납니다.</p>
<h4>둘째, 성공의 기준을 정하고 증명합니다</h4>
<p>합의한 지표로 효과를 보여 줍니다. 네 번째 문단도 충분히 길게 씁니다.</p>
</article><aside><h3>인기 글</h3><p>사이드바 글입니다.</p></aside></body></html>"""


def test_extract_blocks_restores_dropped_subheadings_between_body_paragraphs():
    heads = [t for k, t in extract_blocks(BLOG) if k == "head"]
    assert "첫째, 무엇을 바꿀지 정합니다" in heads
    assert "메뉴 제목" not in heads and "인기 글" not in heads


def test_pm_points_prefers_numbered_heads_and_skips_question_heads():
    blocks = [("head", "왜 엔지니어만으로는 부족해졌나"), ("p", "본문 문장입니다."),
              ("head", "첫째, 무엇을 바꿀지 정합니다"), ("head", "둘째, 성공의 기준을 정하고 증명합니다"),
              ("head", "셋째, 현장에서 배운 것을 남깁니다")]
    assert pm_points(blocks) == ["무엇을 바꿀지 정합니다", "성공의 기준을 정하고 증명합니다", "현장에서 배운 것을 남깁니다"]


def test_dangling_sentences_are_skipped():
    blocks = [("p", "담당자들이 자주 하는 이야기는 대개 이렇게 이어집니다. 실제 고민은 AI가 아닌 다른 데 있는 경우가 많았습니다.")]
    assert news_summary(blocks) == ["실제 고민은 AI가 아닌 다른 데 있는 경우가 많았습니다."]


def test_changed_sentence_skips_background():
    blocks = [("p", "2024년 6월 국내에 도입된 이후 누적 400만 개 이상의 동영상에 제품 태그가 적용됐습니다.")]
    assert changed_sentence(blocks) is None


def test_story_fields_ignores_intro_sentences_and_result_without_numbers():
    blocks = [
        ("p", "이 글에서는 AI 코드 리뷰어에 멀티 에이전트 설계를 적용한 과정을 소개합니다."),
        ("p", "결과물은 꽤 만족스럽지만 비용이 걱정이었습니다."),
        ("p", "이 글에서는 멀티 에이전트 기반의 시스템을 개발하며 마주한 고민과 설계를 이야기해 보려고 합니다."),
        ("p", "그래서 분석 에이전트와 검증 에이전트를 분리하는 구조를 만들었습니다."),
        ("p", "하루 평균 리뷰하는 PR 수는 약 6배로 늘었고 꾸준히 증가하고 있습니다."),
    ]
    f = story_fields(blocks)
    assert f["tech"] == "그래서 분석 에이전트와 검증 에이전트를 분리하는 구조를 만들었습니다."
    assert f["result"] == "하루 평균 리뷰하는 PR 수는 약 6배로 늘었고 꾸준히 증가하고 있습니다."


def test_pm_points_skip_toc_and_audience_lists():
    blocks = [("p", "목차"), ("item", "기존 운영 문의에는 어떻게 답해 왔나"), ("item", "운영 문의 속에 숨은 구조"),
              ("p", "발표 대상"), ("item", "AI 에이전트에 관심 있는 개발자"), ("item", "운영 업무를 줄이고 싶은 분"),
              ("p", "핵심은 결정의 기준을 먼저 세우는 것입니다.")]
    assert pm_points(blocks) == ["핵심은 결정의 기준을 먼저 세우는 것입니다."]


def test_story_fields_problem_skips_solution_sentences_and_list_items():
    blocks = [("p", "이 글에서는 AI 모델 평가 프레임워크를 만든 과정을 소개합니다."),
              ("p", "OmniEvaluator는 이 문제를 구조적으로 푸는 통합 평가 프레임워크입니다."),
              ("item", "2층 규칙 준수의 문제: 문서에 적어 두었는데 그 순간에 건너뛴다")]
    f = story_fields(blocks)
    assert f["problem"] is None
