from datetime import datetime
from pathlib import Path

from trendfeed.sources.rss import fetch_feed
from trendfeed.classify import is_ai_topical

FIX = Path(__file__).parent / "fixtures"


class FakeResp:
    def __init__(self, text, status=200):
        self.text = text
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


class FakeSession:
    def __init__(self, mapping=None, exc=None):
        self.mapping = mapping or {}
        self.exc = exc

    def get(self, url, timeout=None, **kw):
        if self.exc:
            raise self.exc
        return FakeResp(self.mapping[url])


def test_fetch_feed_parses_fixture():
    xml = (FIX / "sample_rss.xml").read_text(encoding="utf-8")
    s = FakeSession({"u": xml})
    items = fetch_feed("u", "ai", "샘플", session=s)
    assert len(items) == 2  # 제목 없는 항목은 버린다
    a = items[0]
    assert a.title == "오픈AI, 새 모델 공개"
    assert a.url == "https://example.com/a"
    assert a.section == "ai" and a.source == "샘플"
    assert isinstance(a.published, datetime) and a.published.day == 4
    assert a.summary == "Hello world & more"
    assert a.extra == {"feed": "u", "image": "https://example.com/a.png"}
    assert items[1].extra == {"feed": "u"}


def test_fetch_feed_returns_empty_on_error():
    s = FakeSession(exc=RuntimeError("boom"))
    assert fetch_feed("u", "ai", "x", session=s) == []


def test_summary_truncated():
    xml = ("<rss version='2.0'><channel><item><title>t</title><link>l</link>"
           "<description>" + "가" * 2000 + "</description></item></channel></rss>")
    items = fetch_feed("u", "pm", "x", session=FakeSession({"u": xml}))
    assert len(items[0].summary) <= 600


def test_is_ai_topical_korean():
    assert is_ai_topical("사내 챗봇 1년 운영기")
    assert not is_ai_topical("팬톤 올해의 색")


def test_is_ai_topical_english():
    assert is_ai_topical("OpenAI releases a new model")
    assert not is_ai_topical("Pantone color of the year")
    assert not is_ai_topical("He said the chain broke")


def test_is_ai_topical_hyphen_plural_punct():
    assert is_ai_topical("GPT-5 released")
    assert is_ai_topical("AI-powered notes app")
    assert is_ai_topical("Why LLMs fail")
    assert is_ai_topical("The future of AI.")
    assert not is_ai_topical("팬톤 올해의 색")
    assert not is_ai_topical("He said the chain broke")


def test_naive_dates_use_source_timezone():
    """AI타임스·블로터는 '2026-12-06 21:53:42'처럼 시간대 없이 KST를 준다(M2)."""
    xml = ("<rss version='2.0'><channel><item><title>t</title><link>l</link>"
           "<pubDate>2026-12-06 21:53:42</pubDate></item></channel></rss>")
    from datetime import timezone, timedelta
    kst = fetch_feed("u", "ai", "x", session=FakeSession({"u": xml}), tz="Asia/Seoul")[0].published
    assert kst.utcoffset() == timedelta(hours=9)
    assert kst.astimezone(timezone.utc).hour == 12
    utc = fetch_feed("u", "ai", "x", session=FakeSession({"u": xml}))[0].published
    assert utc.tzinfo is None  # 시간대를 모르는 출처는 그대로(UTC로 본다)


def test_real_config_marks_kst_sources():
    from trendfeed import config
    tz = {s["name"]: s.get("tz") for srcs in config.SOURCES.values() for s in srcs}
    assert tz["AI타임스"] == tz["블로터"] == tz["AI포스트"] == tz["테크M"] == "Asia/Seoul"


# ---------- 2026-12-07: 카테고리(서핏), 구글 뉴스 검색 ----------

def test_fetch_feed_keeps_categories():
    xml = ("<rss version='2.0'><channel><item><title>쏘픽 PM이 AI 에이전트로 풀어 본 문제</title>"
           "<link>https://surfit.io/link/a</link><category>프로덕트 관리</category><category>AI 활용</category>"
           "</item><item><title>카테고리 없음</title><link>https://surfit.io/link/b</link></item></channel></rss>")
    got = fetch_feed("u", "pm", "서핏", session=FakeSession({"u": xml}))
    assert got[0].extra["categories"] == ["프로덕트 관리", "AI 활용"]
    assert "categories" not in got[1].extra


GNEWS = """<rss version="2.0"><channel>
<item><title>NH농협은행, 기업뱅킹에 생성형 AI 도입 - 코리아리포트</title>
<link>https://news.google.com/rss/articles/CBMiA?oc=5</link>
<pubDate>Mon, 30 Nov 2026 08:00:00 GMT</pubDate>
<description>&lt;a href="https://news.google.com/rss/articles/CBMiA?oc=5"&gt;NH농협은행, 기업뱅킹에 생성형 AI 도입&lt;/a&gt;&amp;nbsp;&amp;nbsp;&lt;font color="#6f6f6f"&gt;코리아리포트&lt;/font&gt;</description>
<source url="https://www.koreareport.co.kr">코리아리포트</source></item>
<item><title>SK브로드밴드, ‘B world’ 전면 개편…AI 도입 - https://www.moneystorm.kr/</title>
<link>https://news.google.com/rss/articles/CBMiB?oc=5</link>
<source url="https://www.moneystorm.kr">https://www.moneystorm.kr/</source></item>
<item><title>A - B 비교 - 매체 없음</title><link>https://news.google.com/rss/articles/CBMiC?oc=5</link></item>
</channel></rss>"""


def test_fetch_feed_google_news_strips_outlet_and_uses_it_as_source():
    got = fetch_feed("u", "adoption", "구글 뉴스", session=FakeSession({"u": GNEWS}), google_news=True)
    a, b, c = got
    assert a.title == "NH농협은행, 기업뱅킹에 생성형 AI 도입" and a.source == "코리아리포트"
    assert a.summary == ""  # 설명은 제목+매체명뿐이라 쓰지 않는다
    assert a.extra["supplement"] is True and a.extra["via"] == "구글 뉴스"
    assert b.title == "SK브로드밴드, ‘B world’ 전면 개편…AI 도입" and b.source == "moneystorm.kr"
    assert c.title == "A - B 비교 - 매체 없음" and c.source == "구글 뉴스"  # <source>가 없으면 그대로


def test_google_news_skips_machine_translated_outlets():
    xml = ("<rss version='2.0'><channel>"
           "<item><title>유튜브, 안드로이드 오토 지원 - Vietnam.vn</title><link>https://news.google.com/a</link>"
           "<source url='https://vietnam.vn'>Vietnam.vn</source></item>"
           "<item><title>카카오톡, 6차 정기 업데이트 - 이투데이</title><link>https://news.google.com/b</link>"
           "<source url='https://www.etoday.co.kr'>이투데이</source></item></channel></rss>")
    got = fetch_feed("u", "app_update", "구글 뉴스", session=FakeSession({"u": xml}), google_news=True)
    assert [(i.title, i.source) for i in got] == [("카카오톡, 6차 정기 업데이트", "이투데이")]


def test_google_news_skips_truncated_titles():
    """이투데이 같은 매체는 구글 뉴스 제목이 따옴표 안에서 잘려 온다('토스증권, PC 버전 업데이트⋯“차트')."""
    def entry(title, n):
        return (f"<item><title>{title} - 매체</title><link>https://news.google.com/{n}</link>"
                f"<source url='https://m.example'>매체</source></item>")
    xml = ("<rss version='2.0'><channel>" + entry("토스증권, PC 버전 업데이트⋯“차트", 1)
           + entry("카카오톡 &quot;모르는 사람 단톡방 초대에 거절 가능&quot;", 2)
           + entry("쿠팡이츠 &quot;1분만 늦어도 1000원", 3)
           + entry("쿠팡이츠, ‘도착보장’ 전국 확대", 4) + "</channel></rss>")
    got = fetch_feed("u", "app_update", "구글 뉴스", session=FakeSession({"u": xml}), google_news=True)
    assert [i.title for i in got] == ["카카오톡 \"모르는 사람 단톡방 초대에 거절 가능\"", "쿠팡이츠, ‘도착보장’ 전국 확대"]
