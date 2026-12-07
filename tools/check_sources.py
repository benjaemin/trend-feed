"""출처 후보를 실제로 요청해 docs/sources.md 표를 만든다. 네트워크를 쓴다.

실행: python tools/check_sources.py
채택 기준: HTTP 200 + 항목 1개 이상 + 최근 글이 60일 이내. 채택 결과는 사람이
pipeline/trendfeed/config.py 에 옮긴다(filter, 한국어 이름은 거기서 정한다).
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote_plus

import feedparser
import requests
from dateutil import parser as dateparser

UA = "trend-feed-bot/1.0 (personal use)"
TIMEOUT = 10
RECENT_DAYS = 60
OUT = Path(__file__).resolve().parent.parent / "docs" / "sources.md"

# 접속은 되지만 성격이 맞지 않아 정책으로 제외하는 출처(url -> 이유)
ENGLISH = "영어 출처(2026-12-07부터 한국어 글만 받는다)"
POLICY_EXCLUDE = {
    "https://openai.com/news/rss.xml": ENGLISH,
    "https://deepmind.google/blog/rss.xml": ENGLISH,
    "https://blog.google/technology/ai/rss/": ENGLISH,
    "https://huggingface.co/blog/feed.xml": ENGLISH,
    "https://www.microsoft.com/en-us/research/feed/": ENGLISH,
    "https://techcrunch.com/category/artificial-intelligence/feed/": ENGLISH,
    "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml": ENGLISH,
    "https://techcrunch.com/category/apps/feed/": ENGLISH,
    "https://www.theverge.com/rss/index.xml": ENGLISH,
    "https://9to5mac.com/feed/": ENGLISH,
    "https://www.lennysnewsletter.com/feed": ENGLISH,
    "https://www.producttalk.org/feed/": ENGLISH,
    "https://www.producthunt.com/feed": "영어·해외 앱뿐이고 아이콘을 막음(신규 앱은 앱스토어 순위로)",
    "https://techcrunch.com/category/startups/feed/": "영어 출처, 투자·창업 뉴스 위주",
    "https://9to5google.com/feed/": ENGLISH,
    "https://www.svpg.com/feed/": "영어 출처, 글이 한 달에 1~2건",
    "https://creatoreconomy.so/feed": ENGLISH,
    "https://www.reforge.com/blog/rss.xml": ENGLISH,
    "https://www.mindtheproduct.com/feed": "접속은 되지만 JSON 반환(RSS 아님)",
    "https://www.ddaily.co.kr/rss/allArticle.xml": "앱 새 기능 비중이 낮음(블로터·테크M과 겹침)",
}

# (section, name, url, kind, note)  kind: rss | json(실행 단계에서 파싱) | api
C = []


def add(section, name, url, kind="rss", note=""):
    C.append((section, name, url, kind, note))


GNEWS = ("https://news.google.com/rss/search?q=%22AI+%EB%8F%84%EC%9E%85%22+OR+%22%EC%83%9D%EC%84%B1%ED%98%95+AI+"
         "%EB%8F%84%EC%9E%85%22+OR+%22AI+%EC%97%90%EC%9D%B4%EC%A0%84%ED%8A%B8+%EB%8F%84%EC%9E%85%22+when%3A7d"
         "&hl=ko&gl=KR&ceid=KR:ko")

# AI 트렌드
add("ai", "긱뉴스", "https://news.hada.io/rss/news")
add("ai", "AI타임스", "https://www.aitimes.com/rss/allArticle.xml")
add("ai", "AI포스트", "https://www.aipostkorea.com/rss/allArticle.xml")
add("ai", "ZDNet Korea", "https://feeds.feedburner.com/zdkorea", "rss", "종합 IT라 AI 제목 필터")
add("ai", "서핏", "https://www.surfit.io/rss", "rss", "카테고리로 ai·pm 나눔")
add("ai", "OpenAI", "https://openai.com/news/rss.xml")
add("ai", "Google DeepMind", "https://deepmind.google/blog/rss.xml")
add("ai", "Google AI 블로그", "https://blog.google/technology/ai/rss/")
add("ai", "Hugging Face", "https://huggingface.co/blog/feed.xml")
add("ai", "Microsoft Research", "https://www.microsoft.com/en-us/research/feed/")
add("ai", "Anthropic 뉴스(RSS)", "https://www.anthropic.com/news/rss.xml")
add("ai", "TechCrunch AI", "https://techcrunch.com/category/artificial-intelligence/feed/")
add("ai", "The Verge AI", "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml")
add("ai", "Hacker News AI(Algolia)", "https://hn.algolia.com/api/v1/search_by_date?query=llm&tags=story&hitsPerPage=20", "api", "RSS 아님. 단순 파싱이 아니라 제외")
# 앱 새 기능
add("app_update", "블로터(전체 기사)", "https://www.bloter.net/rss/allArticle.xml")
add("app_update", "바이라인네트워크", "https://byline.network/feed/")
add("app_update", "모비인사이드", "https://www.mobiinside.co.kr/feed/")
add("app_update", "테크M", "https://www.techm.kr/rss/allArticle.xml")
add("app_update", "구글 뉴스 검색(앱 새 기능)", "https://news.google.com/rss/search?q=" + quote_plus(
    '(카카오톡 OR 토스 OR 인스타그램 OR 유튜브 OR 챗GPT OR 제미나이 OR 배민 OR 당근마켓 OR 쿠팡이츠 OR "네이버 앱" '
    'OR 스레드 OR 넷플릭스 OR 티맵) ("새 기능" OR 신기능 OR 업데이트 OR "기능 추가" OR 개편) when:3d')
    + "&hl=ko&gl=KR&ceid=KR:ko", "rss", "보충 출처. 알려진 앱 + 기능 낱말 제목만 남김")
add("app_update", "디지털데일리", "https://www.ddaily.co.kr/rss/allArticle.xml")
add("app_update", "TechCrunch Apps", "https://techcrunch.com/category/apps/feed/")
add("app_update", "The Verge", "https://www.theverge.com/rss/index.xml")
add("app_update", "9to5Mac", "https://9to5mac.com/feed/")
add("app_update", "토스 피드(뉴스룸)", "https://blog.toss.im/rss")
add("app_update", "카카오 뉴스룸", "https://www.kakaocorp.com/page/rss")
add("app_update", "9to5Google", "https://9to5google.com/feed/")
# 신규 앱
add("new_apps", "Product Hunt", "https://www.producthunt.com/feed")
add("new_apps", "디스콰이엇", "https://disquiet.io/rss")
add("new_apps", "TechCrunch Startups", "https://techcrunch.com/category/startups/feed/")
add("new_apps", "App Store 한국 무료 순위(Apple Marketing Tools)",
    "https://rss.marketingtools.apple.com/api/v2/kr/apps/top-free/100/apps.json", "json",
    "신규 앱의 유일한 출처(2026-12-07부터). 실행 단계에서 사용, collect_all 대상 아님")
# 국내 도입 사례
add("adoption", "토스 테크", "https://toss.tech/rss.xml")
add("adoption", "우아한형제들 기술블로그", "https://techblog.woowahan.com/feed/")
add("adoption", "카카오 테크", "https://tech.kakao.com/feed/")
add("adoption", "카카오페이 테크", "https://tech.kakaopay.com/rss")
add("adoption", "당근 테크", "https://medium.com/feed/daangn")
add("adoption", "네이버 D2", "https://d2.naver.com/d2.atom")
add("adoption", "LINE 기술블로그(LY)", "https://techblog.lycorp.co.jp/ko/feed/index.xml")
add("adoption", "올리브영 테크", "https://oliveyoung.tech/rss.xml")
add("adoption", "쿠팡 엔지니어링", "https://medium.com/feed/coupang-engineering")
add("adoption", "뱅크샐러드", "https://blog.banksalad.com/rss.xml")
add("adoption", "구글 뉴스 검색(AI 도입)", GNEWS, "rss", "보충 출처. 국내 기업 사례 제목만 남김")
# PM 실무
add("pm", "요즘IT", "https://yozm.wishket.com/magazine/feed/", "rss", "기획·PM 제목 필터")
add("pm", "서핏", "https://www.surfit.io/rss", "rss", "ai 섹션과 같은 피드, 카테고리로 나눔")
add("pm", "무신사 테크", "https://medium.com/feed/musinsa-tech", "rss", "PM 제목 필터")
add("pm", "Lenny's Newsletter", "https://www.lennysnewsletter.com/feed")
add("pm", "Product Talk", "https://www.producttalk.org/feed/")
add("pm", "Mind the Product(feed, 무슬래시)", "https://www.mindtheproduct.com/feed")
add("pm", "Reforge", "https://www.reforge.com/blog/rss.xml")
add("pm", "Silicon Valley Product Group", "https://www.svpg.com/feed/")
add("pm", "Peter Yang (Creator Economy)", "https://creatoreconomy.so/feed")


def check(url, kind):
    """-> (status, count, latest_dt, error)"""
    try:
        r = requests.get(url, headers={"User-Agent": UA}, timeout=TIMEOUT, allow_redirects=True)
    except Exception as e:  # noqa: BLE001
        return None, 0, None, type(e).__name__
    if r.status_code != 200:
        return r.status_code, 0, None, ""
    if kind == "json":
        try:
            n = len(r.json()["feed"]["results"])
        except Exception:  # noqa: BLE001
            n = 0
        return 200, n, None, ""
    if kind == "api":
        try:
            hits = r.json()["hits"]
            dts = [dateparser.parse(h["created_at"]) for h in hits if h.get("created_at")]
            return 200, len(hits), max(dts) if dts else None, ""
        except Exception:  # noqa: BLE001
            return 200, 0, None, "JSON 아님"
    p = feedparser.parse(r.text)
    dts = []
    for e in p.entries:
        for k in ("published", "updated"):
            if e.get(k):
                try:
                    d = dateparser.parse(e[k])
                    if d.tzinfo is None:
                        d = d.replace(tzinfo=timezone.utc)
                    dts.append(d)
                    break
                except (ValueError, TypeError, OverflowError):
                    pass
    latest = max(dts) if dts else None
    if latest is None and p.entries:  # 항목에 날짜가 없으면 피드 갱신 시각으로 대신한다
        for k in ("updated", "published"):
            if p.feed.get(k):
                try:
                    latest = dateparser.parse(p.feed[k])
                    if latest.tzinfo is None:
                        latest = latest.replace(tzinfo=timezone.utc)
                    break
                except (ValueError, TypeError, OverflowError):
                    pass
    return 200, len(p.entries), latest, ("" if p.entries else "항목 없음(HTML 등)")


def main() -> int:
    now = datetime.now(timezone.utc)
    rows = []
    for section, name, url, kind, note in C:
        status, n, latest, err = check(url, kind)
        recent = latest is not None and (now - latest).days <= RECENT_DAYS
        if kind in ("json", "api"):
            verdict, reason = "제외", note or "RSS 아님"
        elif status == 200 and n >= 1 and recent:
            verdict, reason = "채택", note
        else:
            verdict = "제외"
            if status != 200:
                reason = f"HTTP {status}" if status else f"접속 실패({err})"
            elif n < 1:
                reason = err or "항목 없음"
            elif latest is None:
                reason = "날짜 없음"
            else:
                reason = f"최근 글이 {(now - latest).days}일 전"
        if verdict == "채택" and url in POLICY_EXCLUDE:
            verdict, reason = "제외", POLICY_EXCLUDE[url]
        rows.append((section, name, url, status, n, latest, verdict, reason))
        print(section, name, status, n, latest.date() if latest else "-", verdict, reason, flush=True)

    lines = ["# 출처 검증 결과", "",
             f"`python tools/check_sources.py`로 {now.astimezone().strftime('%Y-%m-%d')}에 생성했다. "
             f"채택 기준: HTTP 200, 항목 1개 이상, 최근 글 {RECENT_DAYS}일 이내.", "",
             "| 섹션 | 이름 | URL | 상태 | 항목 수 | 최근 글 | 판정 | 이유 |", "|---|---|---|---|---|---|---|---|"]
    for s, name, url, st, n, latest, v, reason in rows:
        lines.append(f"| {s} | {name} | {url} | {st if st else '-'} | {n} | "
                     f"{latest.date().isoformat() if latest else '-'} | {v} | {reason} |")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
