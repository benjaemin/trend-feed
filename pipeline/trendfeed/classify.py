"""섹션 범위를 규칙으로 가린다(LLM 없이도 돈다). 단어 목록은 임시값이다(docs/REVIEW.md).

- is_ai_topical: 제목이 AI 얘기인지. 데일리브리핑 classify.py의 용어를 옮겼다.
- is_ai_news: AI 카테고리 피드에서 정치·법정 기사와 AI가 아닌 기사를 뺀다.
- is_app_news: 종합 IT 피드에서 앱 새 기능에 가까운 제목만 남긴다.
- is_pm_topical: 기획·PM 실무 글인지(요즘IT·토스·무신사 제목).
- surfit_section: 서핏 글을 카테고리로 ai / pm 중 한 곳에만 보낸다.
- is_adoption_news: 구글 뉴스 검색 결과에서 국내 기업의 AI 도입 사례만 남긴다.
2026-12-07부터 출처가 모두 한국어라 한국어 낱말을 실제 제목으로 맞췄다(tests/test_korean_scope.py).
"""
from __future__ import annotations

import re

_SENT_RE = re.compile(r"(?<=[.!?。])\s+")


def _words(*terms: str) -> re.Pattern:
    """영어 낱말을 단어 경계로 찾는다. 하이픈·문장부호 옆은 경계로 본다(GPT-5, AI-powered)."""
    return re.compile(r"(?<![a-z0-9])(?:" + "|".join(terms) + r")(?![a-z0-9])")


_AI_EN = _words(
    r"ai", r"llms?", r"gpts?", r"rag", r"mcp", r"genai", r"chatgpt", r"openai", r"anthropic", r"claude",
    r"gemini", r"copilot", r"cursor", r"agents?", r"agentic", r"prompts?", r"prompting", r"embeddings?",
    r"context windows?", r"tokens?", r"models?", r"evals?", r"fine-?tun(?:e|es|ed|ing)", r"inference",
    r"transformers?", r"chatbots?", r"machine learning", r"deep learning", r"neural", r"diffusion",
    r"hugging ?face", r"multimodal", r"retrieval",
)

# 한글은 짧아도 다른 단어에 잘 섞이지 않아 부분 문자열로 본다.
_AI_TERMS_KO = (
    "인공지능", "에이전트", "프롬프트", "임베딩", "언어 모델", "언어모델",
    "생성형", "머신러닝", "딥러닝", "파인튜닝", "챗봇", "바이브 코딩", "바이브코딩",
    "클로드", "제미나이", "챗gpt", "챗지피티", "추론 모델", "멀티모달",
    "앤트로픽", "딥마인드", "코파일럿", "퍼플렉시티", "딥시크", "에이전틱", "llm",
)
_HANGUL_RE = re.compile(r"[가-힣]")


def has_hangul(title) -> bool:
    """한국어 글인지(제목에 한글이 한 자라도 있는지). 영어 글은 받지 않는다(2026-12-07)."""
    return isinstance(title, str) and bool(_HANGUL_RE.search(title))


def is_ai_topical(title) -> bool:
    if not isinstance(title, str) or not title.strip():
        return False
    text = title.lower()
    return bool(_AI_EN.search(text)) or any(t in text for t in _AI_TERMS_KO)


# ---------- ai: 카테고리 피드의 정치·법정 기사 ----------

_OFF_AI_EN = _words(
    r"trump", r"biden", r"senate", r"senators?", r"congress", r"congressional", r"capitol hill",
    r"lawmakers?", r"testimony", r"testif(?:y|ies|ied)", r"hearings?(?! aids?)", r"sec filing",
    r"probe", r"prosecut\w*", r"lawsuits?", r"sues", r"sued", r"courts?", r"federal judge",
    r"judges? (?:rules?|ruled|orders?|ordered|blocks?|blocked)", r"indict\w*", r"election", r"ipos?",
)
# 정치·법정·주식 기사(한국어 매체는 한 피드에 다 섞여 온다)
_OFF_AI_KO = ("트럼프", "대통령", "부통령", "의회", "청문회", "국회", "국민의힘", "민주당", "상원", "하원",
              "검찰", "기소", "재판", "소송", "혐의", "무죄", "유죄", "당서기", "녹취록", "선거", "카툰",
              "법원", "판결", "주가", "증시", "코스피", "코스닥", "비트코인", "가상자산", "채권", "주주",
              "공시", "유상증자", "지분", "상장")


def _first_sentence(text: str) -> str:
    text = (text or "").strip()
    return _SENT_RE.split(text, 1)[0] if text else ""


def is_off_topic_news(title, summary="") -> bool:
    """정치·의회·법정 기사인지(제목+첫 문장)."""
    title = title if isinstance(title, str) else ""
    summary = summary if isinstance(summary, str) else ""
    head = f"{title} {_first_sentence(summary)}".lower()
    return bool(_OFF_AI_EN.search(head) or any(t in head for t in _OFF_AI_KO))


def is_ai_news(title, summary="") -> bool:
    """AI 얘기이면서(제목+요약) 정치·법정 기사가 아니어야(제목+첫 문장) 남긴다."""
    title = title if isinstance(title, str) else ""
    summary = summary if isinstance(summary, str) else ""
    return is_ai_topical(f"{title} {summary}") and not is_off_topic_news(title, summary)


# ---------- app_update: 앱 새 기능 ----------

_APP_IN_EN = _words(
    r"apps?", r"updates?", r"updated", r"features?", r"adds?", r"adding", r"added", r"launch(?:es|ed)?",
    r"rolls? out", r"rolling out", r"ios", r"ipados", r"watchos", r"android", r"widgets?", r"integration",
    r"new setting", r"supports?", r"gains?", r"brings", r"now lets", r"lets you", r"redesign(?:s|ed)?",
    # 유명 앱 이름(새 기능 소식에 자주 나온다)
    r"whatsapp", r"instagram", r"threads", r"facebook", r"messenger", r"youtube", r"tiktok", r"snapchat",
    r"spotify", r"netflix", r"chatgpt", r"gemini", r"claude", r"perplexity", r"notion", r"slack",
    r"discord", r"telegram", r"gmail", r"google maps", r"duolingo", r"uber", r"airbnb",
)
_APP_IN_KO = ("앱", "어플", "업데이트", "신기능", "새 기능", "기능 추가", "기능을 추가", "베타",
              "출시", "카카오톡", "카톡", "연동")
_APP_OPEN_RE = re.compile(r"오픈(?!ai|소스|웨이트|런|마켓)")  # '서비스 오픈'만. 오픈AI·오픈소스는 아니다
_APP_OUT_EN = _words(
    r"deals?", r"sale", r"vs\.?", r"which should you buy", r"reviews?", r"rumou?rs?", r"rumored",
    r"cases?", r"bands?", r"podcast", r"overtime", r"coming (?:next|later|soon|early)",
    r"next year", r"lay(?:s|ing)? off", r"layoffs?", r"gift guide", r"best", r"report", r"reportedly",
    r"leak(?:s|ed)?", r"hands-on",
)
_APP_OUT_RE = re.compile(r"\$\d|\d+% off|: report$|\b(?:daily|weekly):")
_APP_OUT_KO = ("할인", "특가", "최저가", "리뷰", "루머", "자사주", "배당", "주총", "ipo", "실적",
               # 게임 소식(신규 앱처럼 게임은 뺀다)
               "게임", "리니지", "배그", "원신", "e스포츠", "[agf", "[pgc", "사전등록", "[주말에",
               ) + _OFF_AI_KO


def is_app_news(title, strict: bool = True) -> bool:
    """strict=True(종합 피드): 앱·기능 낱말이 있어야 하고 잡음 낱말이 없어야 한다.
    strict=False(앱 카테고리 피드): 잡음 낱말만 뺀다."""
    if not isinstance(title, str) or not title.strip():
        return False
    t = title.lower()
    if _APP_OUT_EN.search(t) or _APP_OUT_RE.search(t) or any(k in t for k in _APP_OUT_KO):
        return False
    if not strict:
        return True
    return bool(_APP_IN_EN.search(t) or _APP_OPEN_RE.search(t)) or any(k in t for k in _APP_IN_KO)


# ---------- app_update: 구글 뉴스 앱 검색 보충 ----------

# 앞뒤에 한글이 붙으면 다른 낱말이다(토스트, 셀토스, 제주 당근은 걸러도 '당근 쪄서'는 기능 낱말에서 걸린다)
_KNOWN_APP_RE = re.compile(
    r"(?<![가-힣])(?:카카오톡|카톡|카카오맵|카카오t|토스(?!트)|인스타그램|유튜브|챗gpt|chatgpt|제미나이|클로드|"
    r"배민|배달의민족|당근|쿠팡이츠|쿠팡플레이|네이버 ?앱|네이버 ?지도|스레드|넷플릭스|티맵|왓츠앱|틱톡|멜론)"
    r"|앱(?![가-힣])|ios|안드로이드")
_FEATURE_KO = ("업데이트", "기능", "추가", "도입", "개편", "탑재", "연동", "지원", "출시", "확대",
               "가능", "선보", "선봬")  # '오픈'은 _APP_OPEN_RE로 본다(오픈AI 제외)
# 쇼핑 행사·연예·장애·주식처럼 앱 이름은 나와도 새 기능이 아닌 기사
_FEATURE_OUT_KO = ("채널", "팝업", "이벤트", "경품", "행사", "기념", "프로모션", "브이로그", "조회수", "뒷광고",
                   "장애", "먹통", "오류", "해킹", "유출", "매출", "영업이익", "과징금", "공정위", "주식",
                   "로스트아크", "아카이브", "정책", "수익", "축제", "상생")


def is_app_feature_news(title) -> bool:
    """구글 뉴스 검색 결과에서 '앱 X가 기능 Y를 더했다' 기사만 남긴다.
    알려진 앱 이름(또는 '앱')과 기능 낱말이 같이 있어야 하고, app 필터의 잡음 낱말(게임·주식·정치·딜)과
    행사·연예·장애 기사는 뺀다."""
    if not isinstance(title, str) or not title.strip():
        return False
    t = title.lower()
    if _APP_OUT_EN.search(t) or _APP_OUT_RE.search(t) or any(k in t for k in _APP_OUT_KO + _FEATURE_OUT_KO):
        return False
    return bool(_KNOWN_APP_RE.search(t)) and (any(k in t for k in _FEATURE_KO) or bool(_APP_OPEN_RE.search(t)))


# ---------- pm: 기획·PM 실무 ----------

# 영문 약어는 대소문자 그대로 본다(PO ≠ POS, post). 한글이 붙어도 된다("PM이").
_PM_EN = re.compile(r"(?<![A-Za-z])(?:PM|PO|PMF|UX|FDE|AX|MVP|OKR|KPI|CTR|A/B)(?![A-Za-z])")
_PM_KO = ("기획", "프로덕트", "제품", "지표", "실험", "에이전트", "사용자", "유저", "전환율", "리서치",
          "로드맵", "우선순위", "의사결정", "일하는 방식", "협업", "온보딩", "그로스", "비개발자", "성과", "회고")
_PM_OUT_KO = ("모집", "채용", "참가", "신청", "할인")


def is_pm_topical(title) -> bool:
    """기획·PM 실무 제목인지. 행사·채용 모집 글은 뺀다."""
    if not isinstance(title, str) or not title.strip():
        return False
    if any(k in title for k in _PM_OUT_KO):
        return False
    return bool(_PM_EN.search(title)) or any(k in title.lower() for k in _PM_KO)


# ---------- 서핏: 카테고리로 섹션 나누기 ----------

SURFIT_PM_CORE = {"프로덕트 관리", "서비스 기획", "일반 기획", "UX 리서치"}
SURFIT_PM_SOFT = {"UI/UX", "AI 활용"}  # 개발 카테고리와 같이 붙으면 pm이 아니다
SURFIT_CAREER = {"커리어"}  # 제목이 PM 얘기일 때만 pm(창업·브랜드 에세이가 많다)
SURFIT_DEV = {"일반 개발", "프론트엔드", "백엔드", "인프라 · DevOps", "데이터베이스", "보안", "모바일"}
SURFIT_AI = {"AI 트렌드", "AI · 머신러닝", "AI 활용"}
SURFIT_NEWS = {"프로덕트 소식"}  # 제목이 AI 얘기일 때만 ai


def surfit_section(title, categories, summary="") -> str | None:
    """서핏 글 하나를 "pm" / "ai" / None 중 한 곳에만 보낸다(같은 글이 두 섹션에 나오지 않게).
    pm이 먼저다: PM 카테고리가 있으면 AI 카테고리가 같이 있어도 pm. 정치·법정·주식 기사는 어디에도 안 보낸다."""
    cats = {c for c in (categories or []) if isinstance(c, str)}
    if not cats or is_off_topic_news(title, summary):
        return None
    if cats & SURFIT_PM_CORE or (cats & SURFIT_PM_SOFT and not cats & SURFIT_DEV):
        return "pm"
    if cats & SURFIT_CAREER and not cats & SURFIT_DEV and is_pm_topical(title):
        return "pm"
    if cats & SURFIT_AI or (cats & SURFIT_NEWS and is_ai_topical(title)):
        return "ai"
    return None


# ---------- adoption: 구글 뉴스 "AI 도입" 검색 ----------

_ADOPT_VERBS = ("도입", "적용", "구축", "활용")
# 공급사 홍보·행사·조사 기사
_ADOPT_OUT = ("지원", "인증", "세미나", "교육", "특강", "포럼", "컨퍼런스", "행사", "채용", "조사", "설문",
              "응답", "전망", "투자 유치", "투자 확대", "제공", "실습")
_FOREIGN = ("美", "日", "中", "印", "英", "佛", "獨", "韓", "미국", "일본", "중국", "인도", "영국", "유럽")
# 정부·공공기관 주어(식약처, 의정부시, 중기부, 창업진흥원, 가스안전公 …)
_GOV_SUFFIX = re.compile(r"(?:부|처|청|시|군|구|원|公|공사|공단|위원회|협회|의회|시회|센터)$")
_GENERIC_SUBJECT = ("기업", "중소", "대기업", "직장인", "국내")
_QUOTES = "\"“”'‘’「」『』"


def is_adoption_news(title) -> bool:
    """'회사명, …에 AI 도입' 꼴의 국내 기업 사례만 남긴다.
    주어(첫 쉼표 앞)가 한글 회사명(한글 2자 이상)이어야 하고, 정부·공공기관·해외·조사·공급사 홍보·정치·주식 기사는 뺀다."""
    if not isinstance(title, str) or "," not in title:
        return False
    if not is_ai_topical(title) or not any(v in title for v in _ADOPT_VERBS):
        return False
    if is_off_topic_news(title) or any(k in title for k in _ADOPT_OUT) or any(k in title for k in _FOREIGN):
        return False
    subject = title.split(",", 1)[0].strip()
    if not subject or len(subject) > 20 or len(_HANGUL_RE.findall(subject)) < 2 or "%" in subject:
        return False
    if any(q in subject for q in _QUOTES) or is_ai_topical(subject) or subject.startswith(_GENERIC_SUBJECT):
        return False
    return not any(_GOV_SUFFIX.search(tok) for tok in re.split(r"[·\s]+", subject) if tok)


# ---------- 질문형 제목 ----------

_Q_KO = re.compile(r"(?:까요?|나요|가요|는가|은가|인가|습니까|는지요?|을지)[.!…\s]*$")
_Q_EN_START = re.compile(r"^(?:is|are|was|were|can|could|should|will|would|does|do|did|has|have)\s", re.I)
_Q_EN_TAIL = re.compile(r"\bor (?:is|isn't|are|was|does|did|will|can) (?:he|she|it|they|we|you|i)\W*$", re.I)


def is_question(title) -> bool:
    """질문형 제목인지(물음표, 한국어 의문 어미, 영어 도치·'or is he' 꼬리). 'How to', 'Why X is'는 사실형으로 본다."""
    if not isinstance(title, str):
        return False
    t = title.strip()
    if not t:
        return False
    if "?" in t or "？" in t:
        return True
    return bool(_Q_KO.search(t) or _Q_EN_START.search(t) or _Q_EN_TAIL.search(t))
