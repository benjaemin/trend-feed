from datetime import datetime, timezone

from trendfeed.dedup import dedup
from trendfeed.models import Item


def mk(title, url, source="A", pub=None, section="ai"):
    return Item(section=section, source=source, title=title, url=url,
                published=pub or datetime(2026, 12, 5, tzinfo=timezone.utc))


def test_dedup_merges_same_url_with_utm():
    a = mk("Hello world", "https://Example.com/post/?utm_source=x#top", "A")
    b = mk("Totally different words here", "https://example.com/post", "B")
    out = dedup([a, b])
    assert len(out) == 1
    assert out[0].extra["coverage"] == 2


def test_dedup_merges_similar_titles_and_counts_coverage():
    a = mk("OpenAI releases new GPT model today", "https://a.com/1", "A")
    b = mk("OpenAI releases new GPT model", "https://b.com/2", "B")
    c = mk("Unrelated cooking recipe", "https://c.com/3", "C")
    out = dedup([a, b, c])
    assert len(out) == 2
    assert out[0].extra["coverage"] == 2
    assert out[0].extra["sources"] == ["A", "B"]
    assert out[1].extra["coverage"] == 1


# ---------- C1: 쿼리로 글을 구분하는 출처(AI타임스, 블로터) ----------

def test_dedup_keeps_articles_that_differ_only_by_query_id():
    a = mk("오픈AI, 연환산 매출 정체", "https://www.aitimes.com/news/articleView.html?idxno=1001", "AI타임스")
    b = mk("알리바바, 큐원4 공개", "https://www.aitimes.com/news/articleView.html?idxno=1002", "AI타임스")
    assert len(dedup([a, b])) == 2


def test_normalize_url_keeps_ids_and_drops_tracking():
    from trendfeed.dedup import normalize_url
    u = normalize_url("https://WWW.Bloter.net/news/articleView.html?utm_source=rss&idxno=7&fbclid=x&ref=feed")
    assert u == "https://www.bloter.net/news/articleView.html?idxno=7"
    assert normalize_url("https://a.com/p/?b=2&a=1") == normalize_url("https://a.com/p?a=1&b=2")


# ---------- C3: 다른 매체가 같은 소식을 다룬 경우 ----------

def mk2(title, url, source, summary="", hours=0, section="ai"):
    from datetime import timedelta
    return Item(section=section, source=source, title=title, url=url,
                published=datetime(2026, 12, 5, tzinfo=timezone.utc) + timedelta(hours=hours),
                summary=summary)


def test_dedup_merges_crypto_story_from_three_outlets():
    # 12-06 피드의 실제 제목·첫 문장
    a = mk2("Joint statement from OpenAI and Anthropic on recent advances in cryptography",
            "https://openai.com/index/joint-statement", "OpenAI",
            "OpenAI and Anthropic report weaknesses in some cryptography used online and support faster adoption "
            "of NIST’s post-quantum standards, which are unaffected.")
    b = mk2("OpenAI and Anthropic say newfound cryptography vulnerabilities ‘aren’t an immediate threat’",
            "https://techcrunch.com/2026/12/05/crypto", "TechCrunch AI",
            "OpenAI and Anthropic released a joint statement discussing recent research that apparently set off "
            "alarms at federal security agencies.", hours=3)
    c = mk2("OpenAI and Anthropic found ‘weaknesses’ in internet cryptography",
            "https://www.theverge.com/ai/1/crypto", "The Verge AI",
            "OpenAI and Anthropic released a joint statement saying they had separately identified weaknesses in "
            "the cryptography that underlies internet security.", hours=5)
    other = mk2("YouTube says it’s cutting off ‘fully AI’ tracks from subscription payouts",
                "https://techcrunch.com/2026/12/05/yt", "TechCrunch AI",
                "YouTube stopped short of removing or fully demonetizing AI-generated music.", hours=1)
    out = dedup([a, b, c, other])
    assert len(out) == 2
    merged = next(i for i in out if i.extra["coverage"] == 3)
    assert merged.source == "OpenAI"  # 가장 먼저 나온 글이 대표
    assert set(merged.extra["sources"]) == {"OpenAI", "TechCrunch AI", "The Verge AI"}


def test_dedup_merges_yo_relaunch_across_outlets():
    # 12-07 app_update의 실제 두 장(69cd96645768, 82746d557295)
    a = mk2("Yo, one of the most pointless apps ever, is back", "https://www.theverge.com/apps/1/yo",
            "The Verge", "A decade after it originally shut down, Yo is back.", section="app_update")
    b = mk2("Yo is back to remind us of a time when the internet was fun", "https://techcrunch.com/yo",
            "TechCrunch Apps", "Yo, the once-viral one-word messenger from 2014 gets a modern reboot with "
            "end-to-end encryption, widgets, and more.", hours=2, section="app_update")
    assert len(dedup([a, b])) == 1


def test_dedup_keeps_unrelated_stories_apart():
    # 같은 출처·같은 회사라도 다른 소식은 묶지 않는다(실제 2026-12 제목)
    pairs = [
        ("OpenAI and Salesforce expand partnership to bring Salesforce workflows to ChatGPT", "OpenAI",
         "OpenAI and AWS expand partnership at re:Invent", "OpenAI"),
        ("Google fixes Authenticator bug that locked iPhone users out of their accounts", "TechCrunch Apps",
         "WhatsApp is urging iPhone users to update iOS amid ongoing security threats", "9to5Mac"),
        ("알리바바, 20년 된 수학 추측 반박한 AI 공개…미중 AI 연구 경쟁 가열", "AI타임스",
         "알리바바, 대형급 성능에 노트북서 구동하는 '큐원4-35B-A3B' 공개", "AI타임스"),
        ("iOS 27.3: New features, release date, more", "9to5Mac",
         "Apple announces The Morning Show season 5 release date", "9to5Mac"),
        ("Jensen Huang does not recall", "TechCrunch AI",
         "Sierra completes 3 months of work in 2 days with Codex", "OpenAI"),
    ]
    for t1, s1, t2, s2 in pairs:
        a = mk2(t1, "https://a.com/" + t1[:5], s1)
        b = mk2(t2, "https://b.com/" + t2[:5], s2, hours=1)
        assert len(dedup([a, b])) == 2, (t1, t2)


def test_dedup_does_not_merge_far_apart_dates():
    a = mk2("Spotify Wrapped 2026 introduces Audio Twins", "https://a.com/1", "A")
    b = mk2("Spotify Wrapped Audio Twins explained", "https://b.com/2", "B", hours=24 * 10)
    assert len(dedup([a, b])) == 2
