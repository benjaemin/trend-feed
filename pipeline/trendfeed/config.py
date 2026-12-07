"""수집 출처. 2026-12-07에 한국어 출처로 바꿨다(영어 글·번역은 받지 않는다). 모든 주소를 그날 직접 받아 확인했다.

filter(규칙은 classify.py, 이름표는 collect.FILTERS):
- "ai": AI 관련 제목만 남긴다(주제가 섞인 출처). 정치·법정·주식 기사는 뺀다.
- "ai_news": AI 전문 매체에서 AI가 아닌 글과 정치·법정·주식 기사를 뺀다.
- "app": 종합 IT 매체에서 앱 새 기능에 가까운 제목만 남긴다(게임·주식·정치 제외).
- "pm": 기획·PM 실무 제목만 남긴다.
- "surfit_ai" / "surfit_pm": 서핏 카테고리로 한 글을 ai·pm 중 한 곳에만 보낸다(pm 먼저).
- "adoption_news": 구글 뉴스 검색에서 '회사명, …에 AI 도입' 꼴의 국내 기업 사례만 남긴다.
- "app_news": 구글 뉴스 검색에서 '알려진 앱 + 기능 낱말' 기사만 남긴다(행사·연예·장애·주식·게임 제외).
tz: 시간대 없이 날짜를 주는 출처의 시간대(AI타임스·AI포스트·블로터·테크M은 KST).
google_news: 구글 뉴스 검색 RSS(제목 끝 매체명을 출처로 쓴다. sources/rss.py).
제목에 한글이 없는 글은 출처와 상관없이 수집 단계에서 뺀다(collect.py).
뺀 출처: 영어 출처 전부(OpenAI, Google DeepMind, Google AI, Hugging Face, Microsoft Research, TechCrunch,
The Verge, 9to5Mac, Lenny's Newsletter, Product Talk). 우아한형제들 기술블로그는 봇 접근에 403이라 못 넣었다.
신규 앱은 RSS 출처가 없다. 실행 단계에서 앱스토어 한국 무료 순위로 만든다(sources/apps.py).
"""
from __future__ import annotations

from urllib.parse import quote_plus



def google_news_url(query: str) -> str:
    return "https://news.google.com/rss/search?q=" + quote_plus(query) + "&hl=ko&gl=KR&ceid=KR:ko"


# 구글 뉴스 검색 보충. 일반 출처 글보다 뒤에 둔다(select._rank). 검색어는 2026-12-07 결과로 맞췄다.
# 국내 AI 도입 사례: 최근 7일
ADOPTION_NEWS_QUERY = '"AI 도입" OR "생성형 AI 도입" OR "AI 에이전트 도입" when:7d'
# 앱 새 기능: 알려진 앱 + 기능 낱말, 최근 3일. '출시'·'네이버'를 넣으면 쇼핑 상품 출시·행사 기사로 넘친다.
APP_NEWS_QUERY = ('(카카오톡 OR 토스 OR 인스타그램 OR 유튜브 OR 챗GPT OR 제미나이 OR 배민 OR 당근마켓 OR 쿠팡이츠 '
                  'OR "네이버 앱" OR 스레드 OR 넷플릭스 OR 티맵) ("새 기능" OR 신기능 OR 업데이트 OR "기능 추가" OR 개편) '
                  'when:3d')
ADOPTION_NEWS_URL = google_news_url(ADOPTION_NEWS_QUERY)
APP_NEWS_URL = google_news_url(APP_NEWS_QUERY)
SURFIT_URL = "https://www.surfit.io/rss"

SOURCES: dict[str, list[dict]] = {
    "ai": [
        {"url": "https://news.hada.io/rss/news", "name": "긱뉴스", "filter": "ai"},
        {"url": "https://www.aitimes.com/rss/allArticle.xml", "name": "AI타임스", "filter": "ai_news", "tz": "Asia/Seoul"},
        {"url": "https://www.aipostkorea.com/rss/allArticle.xml", "name": "AI포스트", "filter": "ai_news",
         "tz": "Asia/Seoul"},
        {"url": "https://feeds.feedburner.com/zdkorea", "name": "ZDNet Korea", "filter": "ai"},
        {"url": SURFIT_URL, "name": "서핏", "filter": "surfit_ai"},
    ],
    "app_update": [
        {"url": "https://www.bloter.net/rss/allArticle.xml", "name": "블로터", "filter": "app", "tz": "Asia/Seoul"},
        {"url": "https://byline.network/feed/", "name": "바이라인네트워크", "filter": "app"},
        {"url": "https://www.mobiinside.co.kr/feed/", "name": "모비인사이드", "filter": "app"},
        {"url": "https://www.techm.kr/rss/allArticle.xml", "name": "테크M", "filter": "app", "tz": "Asia/Seoul"},
        {"url": APP_NEWS_URL, "name": "구글 뉴스", "filter": "app_news", "google_news": True},
    ],
    "adoption": [
        {"url": "https://toss.tech/rss.xml", "name": "토스 테크", "filter": "ai"},
        {"url": "https://tech.kakao.com/feed/", "name": "카카오 테크", "filter": "ai"},
        {"url": "https://tech.kakaopay.com/rss", "name": "카카오페이 테크", "filter": "ai"},
        {"url": "https://medium.com/feed/daangn", "name": "당근 테크", "filter": "ai"},
        {"url": "https://d2.naver.com/d2.atom", "name": "네이버 D2", "filter": "ai"},
        {"url": "https://techblog.lycorp.co.jp/ko/feed/index.xml", "name": "LINE 기술블로그", "filter": "ai"},
        {"url": "https://oliveyoung.tech/rss.xml", "name": "올리브영 테크", "filter": "ai"},
        {"url": "https://blog.banksalad.com/rss.xml", "name": "뱅크샐러드", "filter": "ai"},
        {"url": ADOPTION_NEWS_URL, "name": "구글 뉴스", "filter": "adoption_news", "google_news": True},
    ],
    "pm": [
        {"url": "https://yozm.wishket.com/magazine/feed/", "name": "요즘IT", "filter": "pm"},
        {"url": SURFIT_URL, "name": "서핏", "filter": "surfit_pm"},
        {"url": "https://toss.tech/rss.xml", "name": "토스 테크", "filter": "pm"},
        {"url": "https://medium.com/feed/musinsa-tech", "name": "무신사 테크", "filter": "pm"},
    ],
}
