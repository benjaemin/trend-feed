# 출처 검증 결과

`python tools/check_sources.py`로 2026-12-07에 생성했다. 채택 기준: HTTP 200, 항목 1개 이상, 최근 글 60일 이내.

| 섹션 | 이름 | URL | 상태 | 항목 수 | 최근 글 | 판정 | 이유 |
|---|---|---|---|---|---|---|---|
| ai | 긱뉴스 | https://news.hada.io/rss/news | 200 | 20 | 2026-12-07 | 채택 |  |
| ai | AI타임스 | https://www.aitimes.com/rss/allArticle.xml | 200 | 50 | 2026-12-07 | 채택 |  |
| ai | AI포스트 | https://www.aipostkorea.com/rss/allArticle.xml | 200 | 50 | 2026-12-07 | 채택 |  |
| ai | ZDNet Korea | https://feeds.feedburner.com/zdkorea | 200 | 30 | 2026-12-07 | 채택 | 종합 IT라 AI 제목 필터 |
| ai | 서핏 | https://www.surfit.io/rss | 200 | 100 | 2026-12-06 | 채택 | 카테고리로 ai·pm 나눔 |
| ai | OpenAI | https://openai.com/news/rss.xml | 200 | 1447 | 2026-12-05 | 제외 | 영어 출처(2026-12-07부터 한국어 글만 받는다) |
| ai | Google DeepMind | https://deepmind.google/blog/rss.xml | 200 | 100 | 2026-12-01 | 제외 | 영어 출처(2026-12-07부터 한국어 글만 받는다) |
| ai | Google AI 블로그 | https://blog.google/technology/ai/rss/ | 200 | 20 | 2026-12-03 | 제외 | 영어 출처(2026-12-07부터 한국어 글만 받는다) |
| ai | Hugging Face | https://huggingface.co/blog/feed.xml | 200 | 928 | 2026-12-04 | 제외 | 영어 출처(2026-12-07부터 한국어 글만 받는다) |
| ai | Microsoft Research | https://www.microsoft.com/en-us/research/feed/ | 200 | 10 | 2026-11-30 | 제외 | 영어 출처(2026-12-07부터 한국어 글만 받는다) |
| ai | Anthropic 뉴스(RSS) | https://www.anthropic.com/news/rss.xml | 404 | 0 | - | 제외 | HTTP 404 |
| ai | TechCrunch AI | https://techcrunch.com/category/artificial-intelligence/feed/ | 200 | 20 | 2026-12-07 | 제외 | 영어 출처(2026-12-07부터 한국어 글만 받는다) |
| ai | The Verge AI | https://www.theverge.com/rss/ai-artificial-intelligence/index.xml | 200 | 10 | 2026-12-07 | 제외 | 영어 출처(2026-12-07부터 한국어 글만 받는다) |
| ai | Hacker News AI(Algolia) | https://hn.algolia.com/api/v1/search_by_date?query=llm&tags=story&hitsPerPage=20 | 200 | 20 | 2026-12-07 | 제외 | RSS 아님. 단순 파싱이 아니라 제외 |
| app_update | 블로터(전체 기사) | https://www.bloter.net/rss/allArticle.xml | 200 | 50 | 2026-12-07 | 채택 |  |
| app_update | 바이라인네트워크 | https://byline.network/feed/ | 200 | 20 | 2026-12-07 | 채택 |  |
| app_update | 모비인사이드 | https://www.mobiinside.co.kr/feed/ | 200 | 50 | 2026-12-07 | 채택 |  |
| app_update | 테크M | https://www.techm.kr/rss/allArticle.xml | 200 | 50 | 2026-12-07 | 채택 |  |
| app_update | 구글 뉴스 검색(앱 새 기능) | https://news.google.com/rss/search?q=%28%EC%B9%B4%EC%B9%B4%EC%98%A4%ED%86%A1+OR+%ED%86%A0%EC%8A%A4+OR+%EC%9D%B8%EC%8A%A4%ED%83%80%EA%B7%B8%EB%9E%A8+OR+%EC%9C%A0%ED%8A%9C%EB%B8%8C+OR+%EC%B1%97GPT+OR+%EC%A0%9C%EB%AF%B8%EB%82%98%EC%9D%B4+OR+%EB%B0%B0%EB%AF%BC+OR+%EB%8B%B9%EA%B7%BC%EB%A7%88%EC%BC%93+OR+%EC%BF%A0%ED%8C%A1%EC%9D%B4%EC%B8%A0+OR+%22%EB%84%A4%EC%9D%B4%EB%B2%84+%EC%95%B1%22+OR+%EC%8A%A4%EB%A0%88%EB%93%9C+OR+%EB%84%B7%ED%94%8C%EB%A6%AD%EC%8A%A4+OR+%ED%8B%B0%EB%A7%B5%29+%28%22%EC%83%88+%EA%B8%B0%EB%8A%A5%22+OR+%EC%8B%A0%EA%B8%B0%EB%8A%A5+OR+%EC%97%85%EB%8D%B0%EC%9D%B4%ED%8A%B8+OR+%22%EA%B8%B0%EB%8A%A5+%EC%B6%94%EA%B0%80%22+OR+%EA%B0%9C%ED%8E%B8%29+when%3A3d&hl=ko&gl=KR&ceid=KR:ko | 200 | 62 | 2026-12-07 | 채택 | 보충 출처. 알려진 앱 + 기능 낱말 제목만 남김 |
| app_update | 디지털데일리 | https://www.ddaily.co.kr/rss/allArticle.xml | 200 | 0 | - | 제외 | 항목 없음(HTML 등) |
| app_update | TechCrunch Apps | https://techcrunch.com/category/apps/feed/ | 200 | 20 | 2026-12-06 | 제외 | 영어 출처(2026-12-07부터 한국어 글만 받는다) |
| app_update | The Verge | https://www.theverge.com/rss/index.xml | 200 | 10 | 2026-12-07 | 제외 | 영어 출처(2026-12-07부터 한국어 글만 받는다) |
| app_update | 9to5Mac | https://9to5mac.com/feed/ | 200 | 100 | 2026-12-07 | 제외 | 영어 출처(2026-12-07부터 한국어 글만 받는다) |
| app_update | 토스 피드(뉴스룸) | https://blog.toss.im/rss | 200 | 0 | - | 제외 | 항목 없음(HTML 등) |
| app_update | 카카오 뉴스룸 | https://www.kakaocorp.com/page/rss | 404 | 0 | - | 제외 | HTTP 404 |
| app_update | 9to5Google | https://9to5google.com/feed/ | 200 | 100 | 2026-12-06 | 제외 | 영어 출처(2026-12-07부터 한국어 글만 받는다) |
| new_apps | Product Hunt | https://www.producthunt.com/feed | 200 | 50 | 2026-12-06 | 제외 | 영어·해외 앱뿐이고 아이콘을 막음(신규 앱은 앱스토어 순위로) |
| new_apps | 디스콰이엇 | https://disquiet.io/rss | 404 | 0 | - | 제외 | HTTP 404 |
| new_apps | TechCrunch Startups | https://techcrunch.com/category/startups/feed/ | 200 | 19 | 2026-12-06 | 제외 | 영어 출처, 투자·창업 뉴스 위주 |
| new_apps | App Store 한국 무료 순위(Apple Marketing Tools) | https://rss.marketingtools.apple.com/api/v2/kr/apps/top-free/100/apps.json | 200 | 100 | - | 제외 | 신규 앱의 유일한 출처(2026-12-07부터). 실행 단계에서 사용, collect_all 대상 아님 |
| adoption | 토스 테크 | https://toss.tech/rss.xml | 200 | 20 | 2026-12-04 | 채택 |  |
| adoption | 우아한형제들 기술블로그 | https://techblog.woowahan.com/feed/ | 403 | 0 | - | 제외 | HTTP 403 |
| adoption | 카카오 테크 | https://tech.kakao.com/feed/ | 200 | 10 | 2026-12-03 | 채택 |  |
| adoption | 카카오페이 테크 | https://tech.kakaopay.com/rss | 200 | 20 | 2026-11-26 | 채택 |  |
| adoption | 당근 테크 | https://medium.com/feed/daangn | 200 | 10 | 2026-12-03 | 채택 |  |
| adoption | 네이버 D2 | https://d2.naver.com/d2.atom | 200 | 20 | 2026-12-04 | 채택 |  |
| adoption | LINE 기술블로그(LY) | https://techblog.lycorp.co.jp/ko/feed/index.xml | 200 | 50 | 2026-11-30 | 채택 |  |
| adoption | 올리브영 테크 | https://oliveyoung.tech/rss.xml | 200 | 210 | 2026-11-27 | 채택 |  |
| adoption | 쿠팡 엔지니어링 | https://medium.com/feed/coupang-engineering | 200 | 10 | 2024-10-14 | 제외 | 최근 글이 783일 전 |
| adoption | 뱅크샐러드 | https://blog.banksalad.com/rss.xml | 200 | 78 | 2026-11-25 | 채택 |  |
| adoption | 구글 뉴스 검색(AI 도입) | https://news.google.com/rss/search?q=%22AI+%EB%8F%84%EC%9E%85%22+OR+%22%EC%83%9D%EC%84%B1%ED%98%95+AI+%EB%8F%84%EC%9E%85%22+OR+%22AI+%EC%97%90%EC%9D%B4%EC%A0%84%ED%8A%B8+%EB%8F%84%EC%9E%85%22+when%3A7d&hl=ko&gl=KR&ceid=KR:ko | 200 | 100 | 2026-12-07 | 채택 | 보충 출처. 국내 기업 사례 제목만 남김 |
| pm | 요즘IT | https://yozm.wishket.com/magazine/feed/ | 200 | 30 | 2026-12-04 | 채택 | 기획·PM 제목 필터 |
| pm | 서핏 | https://www.surfit.io/rss | 200 | 100 | 2026-12-06 | 채택 | ai 섹션과 같은 피드, 카테고리로 나눔 |
| pm | 무신사 테크 | https://medium.com/feed/musinsa-tech | 200 | 10 | 2026-11-09 | 채택 | PM 제목 필터 |
| pm | Lenny's Newsletter | https://www.lennysnewsletter.com/feed | 200 | 20 | 2026-12-07 | 제외 | 영어 출처(2026-12-07부터 한국어 글만 받는다) |
| pm | Product Talk | https://www.producttalk.org/feed/ | 200 | 15 | 2026-12-01 | 제외 | 영어 출처(2026-12-07부터 한국어 글만 받는다) |
| pm | Mind the Product(feed, 무슬래시) | https://www.mindtheproduct.com/feed | 200 | 0 | - | 제외 | 항목 없음(HTML 등) |
| pm | Reforge | https://www.reforge.com/blog/rss.xml | 500 | 0 | - | 제외 | HTTP 500 |
| pm | Silicon Valley Product Group | https://www.svpg.com/feed/ | 200 | 15 | 2026-11-06 | 제외 | 영어 출처, 글이 한 달에 1~2건 |
| pm | Peter Yang (Creator Economy) | https://creatoreconomy.so/feed | 200 | 20 | 2026-12-06 | 제외 | 영어 출처(2026-12-07부터 한국어 글만 받는다) |
