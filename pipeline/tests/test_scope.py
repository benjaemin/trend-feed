"""섹션 범위 규칙(C2 규칙 층). 실제 2026-12-06/07 제목으로 고정한다. 좋은 글이 살아남는지도 같이 본다."""
import pytest

from trendfeed.classify import is_ai_news, is_ai_topical, is_app_news


# ---------- M10: 부분 문자열 오탐 ----------

@pytest.mark.parametrize("title", [
    "Rotating your auth tokenizer config",  # 'token' 부분 문자열
    "Setting the user-agentless crawler",
    "Data modeling for spreadsheets",
    "A medieval castle reopens",
    "Hacker News retrieves old posts",
])
def test_is_ai_topical_ignores_substrings(title):
    assert not is_ai_topical(title)


@pytest.mark.parametrize("title", [
    "Agents that remember", "New embedding models from Cohere", "Fine-tuning small LLMs",
    "Evals are the new unit tests", "Retrieval tricks for RAG", "Prompting guide",
    "OpenAI and Anthropic found weaknesses in internet cryptography",
])
def test_is_ai_topical_keeps_real_ai_titles(title):
    assert is_ai_topical(title)


# ---------- ai: 카테고리 피드(TechCrunch AI, The Verge AI, AI타임스) ----------

OFF_TOPIC_AI = [
    # 12-07 ai 섹션의 젠슨 황 청문회 3장과 12-06 Palantir 파티
    ("Jensen Huang does not recall",
     "Nvidia CEO Jensen Huang said, “I do not recall” 138 times and “I don’t know” 122 times during his "
     "closed door congressional testimony."),
    ("In new SEC filing, Nvidia faults its own bosses as Huang probe continues",
     "Explaining why its quarterly report is late, the company pointed to a problem with the \"tone at the top.\""),
    ("Trump is flip-flopping on Jensen Huang — or is he?",
     "President Donald Trump is sticking by embattled Nvidia CEO Jensen Huang - for now."),
    ("Brooklyn art space faces backlash after hosting Palantir holiday party",
     "Pioneer Works, a non-profit arts venue in Red Hook, Brooklyn, is facing intense backlash and has been "
     "forced to apologize after hosting Palantir's holiday party"),
    ("Jensen Huang lied to Congress and should be prosecuted, Warren says",
     "The Senate Banking Committee's top Democrat said she would talk with colleagues."),
    ("젠슨 황 의회 조사 녹취록 공개...\"모른다·기억 안 난다\" 260회",
     "젠슨 황 엔비디아 CEO가 미국 의회의 비공개 조사에서 '모른다'는 답변을 260차례나 반복했다."),
    ("트럼프, 초당적 추궁에도 젠슨 황 지지…\"범죄 행위 발견 못 해\"",
     "도널드 트럼프 미국 대통령이 의회 청문회에서 추궁을 받은 젠슨 황 엔비디아 CEO를 옹호했다."),
    ("페루 태양광 설비 1.24GW 중 97% 남부 집중…장관 \"북부행 송전망 포화\"",
     "페루에서 가동 중인 태양광발전소 22곳의 전체 설비용량이 1.24기가와트(GW)에 달했다."),
]


@pytest.mark.parametrize("title,summary", OFF_TOPIC_AI)
def test_ai_news_rejects_politics_legal_and_non_ai(title, summary):
    assert not is_ai_news(title, summary)


GOOD_AI = [
    ("OpenAI and Anthropic say newfound cryptography vulnerabilities ‘aren’t an immediate threat’",
     "OpenAI and Anthropic released a joint statement discussing recent research."),
    ("YouTube says it’s cutting off ‘fully AI’ tracks from subscription payouts",
     "YouTube stopped short of removing or fully demonetizing AI-generated music."),
    ("How to train your robot, with Odyssey CEO Oliver Cameron",
     "We have a fun episode of Decoder today — a live taping at AWS re:Invent. He’s the CEO of Odyssey, "
     "an AI company building world models."),
    ("Dew’s new web browser is an Arc alternative with AI agents", "Dew's new browser is available on Mac."),
    ("Google has a new game-making tool for ‘co-creation’ with AI", "Google is announcing Pillowfort."),
    ("알리바바, 대형급 성능에 노트북서 구동하는 '큐원4-35B-A3B' 공개",
     "알리바바가 일반 노트북에서도 구동할 수 있는 고성능 AI 모델을 공개했다."),
    ("구글, AI 협업 게임 제작 도구 '필로우포트' 공개", "구글이 AI를 활용해 게임을 제작하는 도구를 선보였다."),
    ("OpenAI is restricting its independent evaluators, Apollo Research exec says",
     "OpenAI's pilot for hosting independent evaluators in its lab is already running into complaints."),
]


@pytest.mark.parametrize("title,summary", GOOD_AI)
def test_ai_news_keeps_product_and_model_news(title, summary):
    assert is_ai_news(title, summary)


# ---------- app_update: 종합 피드(The Verge, 9to5Mac, 블로터, 바이라인네트워크) ----------

NOT_APP_FEATURE = [
    "Apple developing new fake leather material to replace TechWoven: report",  # 866d785c3f82
    "[어바웃 삼성重] 해양 데이터센터 승부, 삼성전자와 '동맹 모드'",               # 9f1aa043d0e6
    "Apple Watch SE 3 vs Series 12: Which should you buy this holiday season?",  # 12-06
    "AirPods Pro 3 return to $149 ($100 off), AirPods 5 drop even lower to $89",  # 12-06
    "Framework’s Laptop 12 is still flawed but it’s more fun with Linux",        # 12-06
    "[AGF 2026] 서브컬처 대중화 업고 성장한 AGF, 앞으로는",                        # 12-06
    "Weekend Apple deals: AirPods 5 $89 all-time low, MacBook Air $400 off, more",
    "Security Bite Podcast: Mac’s biggest privacy change in years, explained",
    "9to5Mac Daily: December 4, 2026 – Apple’s agentic plans, more",
    "AirPods Pro 4: Four new features coming next year",
    "와이엠씨, 자사주 38억 추가 소각…배당 규모도 4배 확대",
    "Hallmark’s PlayStation ornament is a great console replica for just $20",
]


@pytest.mark.parametrize("title", NOT_APP_FEATURE)
def test_app_news_rejects_hardware_deals_and_industry(title):
    assert not is_app_news(title)


APP_FEATURE = [
    "Yo, one of the most pointless apps ever, is back",
    "Fortnite launches its ‘next era’ with a new way to play",
    "Indie App Spotlight: ‘Streamlined’ adds the missing widgets you’d like to see on iPhone",
    "Grok Bot adding Apple Health integration in latest update",
    "watchOS 27.2 adds new Apple Watch trick that’s very convenient",
    "iOS 27.3 adds new setting that lots of iPhone Duo users will want to turn on",
    "WhatsApp will make it harder for strangers to contact you by username",
    "Threads now lets users propose and vote on new communities, adds recommendations",
    "Sonos brings Home Screen widgets to its iPhone app, here’s how they work",
    "KG파이낸셜 모빌카드, 대리운전 서비스 '모빌대리' 오픈",
    "카카오톡, 친구탭 개편 업데이트",
]


@pytest.mark.parametrize("title", APP_FEATURE)
def test_app_news_keeps_app_feature_titles(title):
    assert is_app_news(title)


def test_app_news_lite_only_excludes_noise():
    assert is_app_news("8 more iPhone Duo apps that put its foldable screen to good use", strict=False)
    assert is_app_news("Meta’s next social app, IRL, is designed to get people offline", strict=False)
    assert not is_app_news("Best Black Friday app deals: 50% off", strict=False)


# ---------- I5: 질문형 제목 ----------
from trendfeed.classify import is_question  # noqa: E402


@pytest.mark.parametrize("title", [
    "AI가 만든 결과를 그대로 믿고 계신가요?",   # b620991c7368 원문
    "AI가 만든 결과를 그대로 믿고 계신가요",    # ?만 뗀 형태
    "AI가 세상을 바꿀까?", "AI가 세상을 바꿀까", "이 기능은 정말 필요할까요",
    "Trump is flip-flopping on Jensen Huang — or is he",   # 4e02ed2490cf
    "Is AI coming for your job", "Should PMs learn to code?", "Silicon Valley, is this your king?",
    "전방 배치 PM? 전방 배치 마케터? FDE의 진화",
])
def test_is_question_detects_questions(title):
    assert is_question(title)


@pytest.mark.parametrize("title", [
    "How to train your robot, with Odyssey CEO Oliver Cameron",
    "How I AI: My late-2026 model bench + 5 AI video workflows I actually use",
    "Why everyone is hiring forward deployed engineers",
    "What's new in iOS 27.3",
    "토스, 송금 화면에 AI 상담 추가", "운영자의 시간을 아끼는 AI 에이전트 1부", "초보 AX 담당자가 AI보다 먼저 봐야 할 것",
    "Be brief. Be brilliant. Be gone.", "할머니", "어머니의 레시피 앱",
])
def test_is_question_keeps_fact_titles(title):
    assert not is_question(title)


# ---------- 재생성(12-07) 점검에서 나온 두 건 ----------

def test_title_filtered_ai_sources_also_drop_court_stories():
    """긱뉴스('ai' 필터)도 법정 기사는 뺀다. 12-07 재생성에서 a47f9191967c로 들어왔다."""
    from trendfeed.collect import FILTERS
    from trendfeed.models import Item
    court = Item("ai", "긱뉴스", "브라질, YouTube의 가짜 AI 의사에 Google 배상 책임 물어", "https://x/1", None,
                 "상파울루 법원이 가짜 의사로 치료법을 홍보한 YouTube 채널 14개를 폐쇄하고 배상금을 지급하라고 판결함")
    ok = Item("ai", "긱뉴스", "LLM이 제안한 노트 병합을 버그로 보고 프롬프트를 세 번 고쳤는데, 맞는 제안이었다",
              "https://x/2", None, "기사를 넣으면 LLM이 노트를 만드는 Obsidian 플러그인을 만들다가 겪은 일")
    assert not FILTERS["ai"](court)
    assert FILTERS["ai"](ok)

