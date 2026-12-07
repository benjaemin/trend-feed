from trendfeed.images import MAX_FETCHES, fill_images
from trendfeed.models import Card


class Resp:
    def __init__(self, text):
        self.text = text

    def raise_for_status(self):
        pass

    def iter_content(self, chunk_size=1, **kw):
        b = self.text.encode("utf-8")
        for i in range(0, len(b), chunk_size):
            yield b[i:i + chunk_size]

    def close(self):
        pass


class Sess:
    def __init__(self, mapping):
        self.mapping, self.calls = mapping, []

    def get(self, url, timeout=None, **kw):
        self.calls.append((url, timeout))
        v = self.mapping[url]
        if isinstance(v, Exception):
            raise v
        return Resp(v)


def card(n=1, **kw):
    return Card(id=f"c{n}", section="ai", title="t", url=f"https://ex.com/{n}", source="s", **kw)


def test_fill_images_reads_og_image():
    c1, c2 = card(1), card(2)
    s = Sess({
        c1.url: '<head><meta property="og:image" content="https://cdn.ex.com/a.png"></head>',
        c2.url: "<meta content='https://cdn.ex.com/b.png' name='twitter:image'>",
    })
    fill_images([c1, c2], s)
    assert c1.image == "https://cdn.ex.com/a.png"
    assert c2.image == "https://cdn.ex.com/b.png"
    assert s.calls[0][1] == 5


def test_fill_images_resolves_relative_url():
    c1, c2 = card(1), card(2)
    s = Sess({c1.url: '<meta property="og:image" content="/img/a.png">',
              c2.url: '<meta property="og:image" content="javascript:alert(1)">'})
    fill_images([c1, c2], s)
    assert c1.image == "https://ex.com/img/a.png"
    assert c2.image is None


def test_fill_images_keeps_none_on_error():
    c1, c2, c3 = card(1), card(2), card(3, image="https://keep/x.png")
    s = Sess({c1.url: RuntimeError("boom"), c2.url: "<html>no meta</html>"})
    fill_images([c1, c2, c3], s)
    assert c1.image is None and c2.image is None
    assert c3.image == "https://keep/x.png"
    assert len(s.calls) == 2


def test_fill_images_caps_fetches():
    cards = [card(i) for i in range(MAX_FETCHES + 5)]
    s = Sess({c.url: "" for c in cards})
    fill_images(cards, s)
    assert len(s.calls) == MAX_FETCHES


# ---------- I4: 요약이 빈 글은 원문 설명(og:description)으로 채운다 ----------
from datetime import datetime, timezone  # noqa: E402

from trendfeed.images import enrich_items, find_description  # noqa: E402
from trendfeed.models import Item  # noqa: E402


def test_find_description_prefers_og_then_meta():
    page = ('<meta name="description" content="일반 설명">'
            '<meta property="og:description" content="Ash is a &amp; small &lt;b&gt;physical&lt;/b&gt; AI model.">')
    assert find_description(page) == "Ash is a & small physical AI model."
    assert find_description('<meta name="description" content="일반 설명">') == "일반 설명"
    assert find_description("<html></html>") == ""


def test_enrich_items_fills_empty_summaries_and_reuses_image():
    a = Item("ai", "Hugging Face", "Ash", "https://hf.co/blog/ash", datetime(2026, 12, 6, tzinfo=timezone.utc), "")
    b = Item("ai", "OpenAI", "B", "https://openai.com/b", None, "이미 있음.")
    s = Sess({a.url: '<meta property="og:description" content="Ash runs on the edge.">'
                     '<meta property="og:image" content="/ash.png">',
              b.url: '<meta property="og:description" content="덮어쓰면 안 된다.">'})
    assert enrich_items([a, b], s) == 1
    assert a.summary == "Ash runs on the edge." and a.extra["image"] == "https://hf.co/ash.png"
    assert b.summary == "이미 있음." and [u for u, _ in s.calls] == [a.url, b.url]


def test_enrich_items_survives_errors():
    a = Item("ai", "X", "A", "https://x/a", None, "")
    assert enrich_items([a], Sess({a.url: RuntimeError("403")})) == 0
    assert a.summary == ""


def test_fill_images_logs_counts(capsys):
    c1, c2 = card(1), card(2)
    fill_images([c1, c2], Sess({c1.url: '<meta property="og:image" content="https://i/a.png">',
                                c2.url: RuntimeError("x")}))
    assert "[images] filled 1/2" in capsys.readouterr().err


def test_google_news_links_are_not_fetched_for_images_or_descriptions():
    """구글 뉴스 링크는 구글 페이지라 og:image가 구글 로고다. 원문 이미지·설명을 찾지 않는다."""
    from trendfeed.images import enrich_items, fill_images
    from trendfeed.models import Card, Item

    class Boom:
        calls = 0

        def get(self, *a, **kw):
            Boom.calls += 1
            raise AssertionError("should not fetch")
    it = Item("adoption", "코리아리포트", "NH농협은행, 기업뱅킹에 생성형 AI 도입",
              "https://news.google.com/rss/articles/CBMiA?oc=5", None, "")
    assert enrich_items([it], Boom()) == 0
    c = Card(id="x", section="adoption", title="t", url=it.url, source="s")
    fill_images([c], Boom())
    assert c.image is None and Boom.calls == 0


# ---------- 키 없는 경로: 원문 본문을 받아 둔다 ----------
from pathlib import Path  # noqa: E402

ARTICLE = (Path(__file__).parent / "fixtures" / "article_ko.html").read_text(encoding="utf-8")


def test_enrich_items_stores_body_blocks_for_every_article():
    a = Item("app_update", "테스트뉴스", "카카오톡, 대화 요약 기능 추가", "https://news.ex/1", None, "이미 있는 요약.")
    s = Sess({a.url: ARTICLE})
    assert enrich_items([a], s) == 1
    text = " ".join(t for _, t in a.extra["blocks"])
    assert "카나나" in text and "관련기사" not in text
    assert a.summary == "이미 있는 요약."  # 있는 요약은 그대로
    assert a.extra["image"] == "https://img.example/kakao.jpg"


def test_enrich_items_skips_app_store_items():
    app = Item("new_apps", "App Store", "앱", "https://apps.apple.com/kr/app/id1", None, "설명")

    class Boom:
        def get(self, *a, **kw):
            raise AssertionError("should not fetch")
    assert enrich_items([app], Boom()) == 0
    assert "blocks" not in app.extra


def test_pool_dict_drops_body_blocks():
    from trendfeed.select import pool_dict
    it = Item("ai", "X", "제목", "https://x/1", None, "요약", {"blocks": [("p", "본문")], "image": "i.png"})
    d = pool_dict(it)
    assert "blocks" not in d["extra"] and d["extra"]["image"] == "i.png"
    assert "blocks" in it.extra
