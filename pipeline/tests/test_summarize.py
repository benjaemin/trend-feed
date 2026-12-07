import json
from datetime import datetime, timezone

import pytest

from trendfeed import summarize as S
from trendfeed.models import DailyFeed, Item, SECTION_ORDER, SECTION_TITLES, card_id
from trendfeed.schema import validate_feed


class FakeClient:
    def __init__(self, response=None, exc=None):
        self.response, self.exc, self.prompts = response, exc, []

    def generate_json(self, prompt):
        self.prompts.append(prompt)
        if self.exc:
            raise self.exc
        return self.response


def item(section="ai", n=1, summary="첫 문장입니다. 둘째 문장이다. 셋째 문장이다. 넷째 문장이다.", **extra):
    return Item(section, "출처A", f"원제목 {n}", f"https://ex.com/{n}",
                datetime(2026, 12, 6, tzinfo=timezone.utc), summary, extra)


def test_summarize_ai_maps_fields():
    resp = [{"idx": 0, "title": "오픈AI, 새 모델 공개", "summary": ["하나", "둘", "셋"],
             "why": "중요하다.", "terms": [{"term": "RAG", "desc": "검색 결합"}], "tags": ["OpenAI", "모델"]}]
    c = S.summarize_section("ai", [item()], FakeClient(resp))[0]
    assert c.title == "오픈AI, 새 모델 공개"
    assert c.summary == ["하나", "둘", "셋"]
    assert c.why == "중요하다."
    assert c.terms == [{"term": "RAG", "desc": "검색 결합"}]
    assert c.tags == ["OpenAI", "모델"]
    assert c.id == card_id("https://ex.com/1") and c.url == "https://ex.com/1"
    assert c.published and c.image is None


def test_summarize_new_apps_sets_rank_in_order():
    items = [item("new_apps", i, icon=f"i{i}.png") for i in range(1, 4)]
    resp = [{"idx": i, "title": f"앱{i}", "one_liner": "설명", "why_hot": "뜸", "tags": ["a", "b"]} for i in range(3)]
    cards = S.summarize_section("new_apps", items, FakeClient(resp))
    assert [c.rank for c in cards] == [1, 2, 3]
    assert [c.icon for c in cards] == ["i1.png", "i2.png", "i3.png"]
    assert cards[0].one_liner == "설명" and cards[0].why_hot == "뜸"


def test_summarize_falls_back_without_key():
    items = [item(n=i) for i in range(1, 4)]
    cards = S.summarize_section("ai", items, None)
    assert len(cards) == 3
    assert cards[0].title == "원제목 1"
    assert cards[0].summary == ["첫 문장입니다.", "둘째 문장이다.", "셋째 문장이다."]


def test_summarize_falls_back_on_bad_json():
    cards = S.summarize_section("ai", [item(), item(n=2)], FakeClient(exc=ValueError("bad")))
    assert [c.title for c in cards] == ["원제목 1", "원제목 2"]
    cards = S.summarize_section("ai", [item()], FakeClient({"not": "a list"}))
    assert cards[0].title == "원제목 1"


def test_titles_are_clean_text():
    resp = [{"idx": 0, "title": "<i>토스</i>, 기능 &amp; 추가", "summary": ["<b>a</b>", "b", "c"]}]
    c = S.summarize_section("ai", [item()], FakeClient(resp))[0]
    assert "토스" in c.title and "&amp;" not in c.title
    assert "<" not in c.title and c.summary[0] == "a"


def test_pick_try_today_returns_none_without_apps():
    c = S.fallback_card(item("ai"))
    assert S.pick_try_today([c], None) is None
    assert S.pick_try_today([], FakeClient({})) is None


def test_fallback_cards_pass_schema():
    sections = []
    for sec in SECTION_ORDER:
        its = [item(sec, 1, icon="x.png"), item(sec, 2, summary="")]
        its[1].url = f"https://ex.com/{sec}/2"
        its[0].url = f"https://ex.com/{sec}/1"
        sections.append({"id": sec, "title": SECTION_TITLES[sec],
                         "cards": S.summarize_section(sec, its, None)})
    feed = DailyFeed("2026-12-06", "2026-12-06T06:00:00+09:00", None, sections).to_dict()
    assert validate_feed(feed) == []
    pm = sections[4]["cards"][0]
    assert pm.author == "출처A" and len(pm.points) == 3
    assert sections[3]["cards"][0].company == "출처A"
    assert sections[2]["cards"][1].one_liner == ""


def test_summarize_sets_backfill():
    its = [item(backfill=True), item(n=2)]
    for fake in (FakeClient([{"idx": 0, "title": "가"}, {"idx": 1, "title": "나"}]), None):
        cards = S.summarize_section("ai", its, fake)
        assert cards[0].backfill is True and cards[1].backfill is False


def test_summarize_rejects_question_titles_from_llm():
    resp = [{"idx": 0, "title": "AI가 세상을 바꿀까?"}, {"idx": 1, "title": "?"},
            {"idx": 2, "title": "AI가 만든 결과를 그대로 믿고 계신가요"}, {"idx": 3, "title": "토스, AI 상담 추가"}]
    cards = S.summarize_section("ai", [item(n=i) for i in range(1, 5)], FakeClient(resp))
    assert [c.title for c in cards] == ["원제목 1", "원제목 2", "원제목 3", "토스, AI 상담 추가"]


def test_fallback_keeps_question_mark_instead_of_mangling():
    it = item("adoption")
    it.title = "AI가 만든 결과를 그대로 믿고 계신가요?"
    assert S.fallback_card(it).title == "AI가 만든 결과를 그대로 믿고 계신가요?"


def test_summarize_missing_and_extra_idx_use_fallback():
    resp = [{"idx": 1, "title": "둘째"}, {"idx": 9, "title": "엉뚱"}]
    cards = S.summarize_section("ai", [item(), item(n=2)], FakeClient(resp))
    assert [c.title for c in cards] == ["원제목 1", "둘째"]


def test_prompt_contains_rules_and_truncated_summary():
    fake = FakeClient([])
    S.summarize_section("ai", [item(summary="가" * 900)], fake)
    p = fake.prompts[0]
    assert "질문형" in p and "idx" in p and "가" * 600 in p and "가" * 601 not in p


def test_pick_try_today_falls_back_to_top_new_app():
    cards = S.summarize_section("new_apps", [item("new_apps", 1, icon="a.png"), item("new_apps", 2)], None)
    t = S.pick_try_today(cards, None)
    assert t["card_id"] == cards[0].id and t["name"] == "원제목 1"
    assert t["reason"] == "첫 문장입니다." and t["link"] == cards[0].url and t["icon"] == "a.png"
    t2 = S.pick_try_today(cards, FakeClient(exc=RuntimeError("x")))
    assert t2["card_id"] == cards[0].id


def test_pick_try_today_uses_model_choice():
    cards = S.summarize_section("new_apps", [item("new_apps", 1), item("new_apps", 2, icon="b.png")], None)
    t = S.pick_try_today(cards, FakeClient({"idx": 1, "name": "앱2", "reason": "바로 써본다"}))
    assert t["card_id"] == cards[1].id and t["name"] == "앱2" and t["icon"] == "b.png"


class FakeResp:
    def __init__(self, payload, status=200):
        self.payload, self.status_code = payload, status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError("http")

    def json(self):
        return self.payload


def test_gemini_client_request_and_parse():
    calls, sleeps = [], []

    def post(url, **kw):
        calls.append((url, kw))
        return FakeResp({"candidates": [{"content": {"parts": [{"text": '[{"idx": 0}]'}]}}]})

    c = S.GeminiClient("SECRET", "m1", post=post, sleep=sleeps.append)
    assert c.generate_json("hi") == [{"idx": 0}]
    assert c.generate_json("hi") == [{"idx": 0}]
    url, kw = calls[0]
    assert url.endswith("/v1beta/models/m1:generateContent") and "SECRET" not in url
    assert kw["headers"]["x-goog-api-key"] == "SECRET" and kw["timeout"] == 120
    assert kw["json"]["generationConfig"] == {"responseMimeType": "application/json", "temperature": 0.3}
    assert len(sleeps) == 1 and sleeps[0] > 3


def test_gemini_client_raises_on_bad_payload():
    c = S.GeminiClient("k", "m", post=lambda u, **kw: FakeResp({"candidates": []}), sleep=lambda s: None)
    with pytest.raises(Exception):
        c.generate_json("x")
    c = S.GeminiClient("k", "m", post=lambda u, **kw: FakeResp({}, 500), sleep=lambda s: None)
    with pytest.raises(Exception):
        c.generate_json("x")


def test_from_env(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert S.GeminiClient.from_env() is None
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    assert S.GeminiClient.from_env().model == "gemini-2.5-flash"
    monkeypatch.setenv("GEMINI_MODEL", "x")
    assert S.GeminiClient.from_env().model == "x"


class _HTTPErr(Exception):
    def __init__(self):
        self.response = type("R", (), {"status_code": 429})()


def test_fallback_logs_to_stderr_without_secrets(capsys):
    S.summarize_section("ai", [item()], FakeClient(exc=_HTTPErr()))
    err = capsys.readouterr().err
    assert "ai" in err and "_HTTPErr" in err and "429" in err
    assert err.count("\n") == 1


def test_try_today_fallback_logs_to_stderr(capsys):
    c = S.fallback_card(item("new_apps", 1))
    c.rank = 1
    S.pick_try_today([c], FakeClient(exc=ValueError("https://secret?key=abc")))
    err = capsys.readouterr().err
    assert "try_today" in err and "ValueError" in err and "secret" not in err and "abc" not in err


# ---------- C2/C3 LLM 층: 같은 요약 호출 안에서 keep/reject/dup_of ----------

def _resp(n, **over):
    out = [{"idx": i, "title": f"제목{i}", "summary": ["a", "b", "c"], "keep": True} for i in range(n)]
    for i, patch in over.items():
        out[int(i[1:])].update(patch)
    return out


def test_build_section_drops_rejected_and_duplicates_and_trims():
    items = [item(n=i) for i in range(6)]
    resp = _resp(6, i1={"keep": False, "reject": "off_topic"}, i3={"dup_of": 0})
    r = S.build_section("ai", items, FakeClient(resp), limit=3)
    assert [c.title for c in r.cards] == ["제목0", "제목2", "제목4"]
    assert [it.url for it in r.used] == [items[0].url, items[2].url, items[4].url]
    assert {(it.url, why) for it, why in r.rejected} == {(items[1].url, "off_topic"), (items[3].url, "duplicate")}
    assert [it.url for it in r.leftover] == [items[5].url]
    assert r.fell_back is False


def test_build_section_dup_keeps_higher_ranked_member():
    items = [item(n=i) for i in range(3)]
    resp = _resp(3, i0={"dup_of": 2})  # 0이 2의 중복이라고 해도 순위가 높은 0을 남긴다
    r = S.build_section("ai", items, FakeClient(resp), limit=3)
    assert [c.title for c in r.cards] == ["제목0", "제목1"]
    assert [why for _, why in r.rejected] == ["duplicate"]


def test_build_section_renumbers_new_app_ranks_after_screen():
    items = [item("new_apps", i) for i in range(4)]
    resp = [{"idx": i, "title": f"앱{i}", "keep": i != 1, **({"reject": "off_topic"} if i == 1 else {})}
            for i in range(4)]
    r = S.build_section("new_apps", items, FakeClient(resp), limit=10)
    assert [(c.title, c.rank) for c in r.cards] == [("앱0", 1), ("앱2", 2), ("앱3", 3)]


def test_build_section_new_apps_keeps_new_releases_first_after_screen():
    """거른 자리를 남는 후보가 채워도 새로 나온 앱 묶음이 순위 진입·상승보다 앞에 온다."""
    trends = ["새로 나온 앱", "새로 나온 앱", "순위 새로 진입", "새로 나온 앱"]
    items = [item("new_apps", i, trend=t) for i, t in enumerate(trends)]
    resp = [{"idx": i, "title": f"앱{i}", "keep": i != 1, **({"reject": "off_topic"} if i == 1 else {})}
            for i in range(4)]
    r = S.build_section("new_apps", items, FakeClient(resp), limit=3)
    assert [(c.title, c.rank) for c in r.cards] == [("앱0", 1), ("앱3", 2), ("앱2", 3)]
    assert [it.url for it in r.used] == [items[0].url, items[3].url, items[2].url]


def test_build_section_without_client_trims_by_rank():
    items = [item(n=i) for i in range(5)]
    r = S.build_section("ai", items, None, limit=3)
    assert [c.title for c in r.cards] == ["원제목 0", "원제목 1", "원제목 2"]
    assert [it.url for it in r.leftover] == [items[3].url, items[4].url]
    assert r.rejected == [] and r.fell_back is False


def test_build_section_call_failure_falls_back_and_is_reported():
    items = [item(n=i) for i in range(4)]
    r = S.build_section("ai", items, FakeClient(exc=RuntimeError("x")), limit=2)
    assert [c.title for c in r.cards] == ["원제목 0", "원제목 1"]
    assert r.fell_back is True and r.rejected == []


@pytest.mark.parametrize("bad", [
    {"not": "a list"},                                                         # 형식이 틀림
    [{"idx": 0, "title": "하나만", "keep": True}],                                # 절반도 안 옴
    [{"idx": i, "keep": False, "reject": "off_topic"} for i in range(4)],      # 전부 버림 = 의심
    [{"idx": i, "keep": "no", "dup_of": "x"} for i in range(4)],               # keep이 bool이 아님 -> 남김
])
def test_build_section_malformed_screen_uses_rule_result(bad):
    items = [item(n=i) for i in range(4)]
    r = S.build_section("ai", items, FakeClient(bad), limit=3)
    assert len(r.cards) == 3 and r.rejected == []
    assert [it.url for it in r.used] == [it.url for it in items[:3]]


def test_build_section_ignores_out_of_range_dup_and_unknown_reason():
    items = [item(n=i) for i in range(3)]
    resp = _resp(3, i1={"dup_of": 9}, i2={"keep": False, "reject": "boring"})
    r = S.build_section("ai", items, FakeClient(resp), limit=3)
    assert [c.title for c in r.cards] == ["제목0", "제목1"]
    assert r.rejected[0][1] == "other"


@pytest.mark.parametrize("section", ["ai", "app_update", "new_apps", "adoption", "pm"])
def test_prompts_ask_for_screen_fields_and_section_scope(section):
    fake = FakeClient([])
    S.build_section(section, [item(section)], fake, limit=1)
    p = fake.prompts[0]
    assert "- keep:" in p and "- reject:" in p and "- dup_of:" in p
    assert "duplicate" in p and "off_topic" in p
    if section == "new_apps":
        assert "앱스토어" in p and "trend" in p and "지어내지" in p
    if section == "app_update":
        assert "not_app_feature" in p


def test_prompts_tell_model_not_to_invent_for_empty_summaries():
    for sec in ("ai", "app_update", "adoption", "pm"):
        fake = FakeClient([])
        S.build_section(sec, [item(sec, summary="")], fake, limit=1)
        assert "입력 요약이 비어 있으면" in fake.prompts[0], sec


# ---------- I2: 429·5xx·시간 초과는 정해진 횟수만 다시 시도 ----------

class StatusResp(FakeResp):
    def __init__(self, payload, status=200, headers=None):
        super().__init__(payload, status)
        self.headers = headers or {}

    def raise_for_status(self):
        if self.status_code >= 400:
            err = RuntimeError(f"{self.status_code} for url https://x?key=SECRET")
            err.response = self
            raise err


OK = {"candidates": [{"content": {"parts": [{"text": '[{"idx": 0}]'}]}}]}


def _client(responses, sleeps):
    seq = iter(responses)

    def post(url, **kw):
        r = next(seq)
        if isinstance(r, Exception):
            raise r
        return r
    return S.GeminiClient("SECRET", "m", post=post, sleep=sleeps.append, clock=lambda: 0.0)


def test_gemini_retries_429_with_retry_after_then_succeeds(capsys):
    sleeps = []
    c = _client([StatusResp({}, 429, {"Retry-After": "7"}), StatusResp(OK)], sleeps)
    assert c.generate_json("x") == [{"idx": 0}]
    assert 7 in sleeps
    err = capsys.readouterr().err
    assert "429" in err and "SECRET" not in err


def test_gemini_retries_5xx_and_timeout_with_backoff():
    import requests
    sleeps = []
    c = _client([StatusResp({}, 503), requests.Timeout("t"), StatusResp(OK)], sleeps)
    assert c.generate_json("x") == [{"idx": 0}]
    assert [s for s in sleeps if s >= S.RETRY_BACKOFF] == [S.RETRY_BACKOFF, S.RETRY_BACKOFF * 2]


def test_gemini_retry_is_bounded_and_quota_exhaustion_stops_later_calls():
    sleeps, calls = [], []
    c = _client([StatusResp({}, 429)] * (S.MAX_RETRIES + 1), sleeps)
    with pytest.raises(Exception):
        c.generate_json("x")
    assert c.exhausted is True
    with pytest.raises(Exception):  # 남은 섹션은 바로 대체 요약(쿼터를 더 쓰지 않는다)
        c.generate_json("y")


def test_gemini_does_not_retry_client_errors():
    sleeps = []
    c = _client([StatusResp({}, 400), StatusResp(OK)], sleeps)
    with pytest.raises(Exception):
        c.generate_json("x")
    assert sleeps == []


def test_pick_try_today_offers_only_apps_not_news_articles():
    """써보기 링크가 기사로 가지 않게: 신규 앱과 앱스토어 링크의 앱 소식만 후보(M8)."""
    news = S.fallback_card(item("app_update", 1))
    store = S.fallback_card(item("app_update", 2))
    store.url = "https://apps.apple.com/kr/app/x/id1"
    fake = FakeClient({"idx": 0, "name": "X", "reason": "바로 써본다"})
    t = S.pick_try_today([news, store], fake)
    assert t["card_id"] == store.id
    assert '"https://ex.com/1"' not in fake.prompts[0]
    assert S.pick_try_today([news], None) is None


# ---------- 신규 앱: 앱스토어 순위 비교 ----------

INTRO = "피클을 소개합니다. 사용자를 대신해 직접 행동하는 AI 에이전트입니다." + chr(10) + "전화를 겁니다."


def store_item(n=1, summary=INTRO, **extra):
    ex = {"app_id": str(n), "rank": n, "icon": f"https://img/{n}-512.jpg", "trend": "새로 나온 앱",
          "genre": "생산성", **extra}
    return Item("new_apps", "App Store", f"앱 {n}", f"https://apps.apple.com/kr/app/id{n}", None, summary, ex)


def test_fallback_card_new_apps_carries_trend_genre_and_skips_short_intro():
    c = S.fallback_card(store_item())
    assert c.trend == "새로 나온 앱" and c.genre == "생산성" and c.icon == "https://img/1-512.jpg"
    assert c.one_liner == "사용자를 대신해 직접 행동하는 AI 에이전트입니다."
    d = c.to_dict()
    assert d["trend"] == "새로 나온 앱" and d["genre"] == "생산성"
    # 짧은 문장뿐이면 첫 문장을 그대로 쓴다
    assert S.fallback_card(store_item(summary="짧은 소개.")).one_liner == "짧은 소개."
    # 다른 섹션은 trend·genre를 내보내지 않는다
    assert "trend" not in S.fallback_card(item("ai")).to_dict()


def test_new_apps_payload_gives_trend_and_genre():
    fake = FakeClient([])
    S.build_section("new_apps", [store_item()], fake, limit=7)
    body = fake.prompts[0]
    payload = json.loads(body[body.index("입력 글 목록(JSON):") + len("입력 글 목록(JSON):"):])
    assert payload[0]["trend"] == "새로 나온 앱" and payload[0]["genre"] == "생산성"
    fake2 = FakeClient([])
    S.build_section("ai", [item("ai")], fake2, limit=1)
    assert '"trend"' not in fake2.prompts[0]


def test_new_apps_model_cannot_overwrite_trend():
    resp = [{"idx": 0, "title": "피클", "one_liner": "대신 전화하고 주문하는 AI 비서", "trend": "인기 급상승",
             "keep": True}]
    r = S.build_section("new_apps", [store_item()], FakeClient(resp), limit=7)
    c = r.cards[0]
    assert c.trend == "새로 나온 앱" and c.one_liner == "대신 전화하고 주문하는 AI 비서" and c.rank == 1


def test_try_today_fallback_picks_top_app_store_app():
    r = S.build_section("new_apps", [store_item(1), store_item(2, trend="순위 새로 진입")], None, limit=7)
    t = S.pick_try_today(r.cards, None)
    assert t["card_id"] == r.cards[0].id and t["link"] == "https://apps.apple.com/kr/app/id1"
    assert t["icon"] == "https://img/1-512.jpg"
    assert t["reason"] == "앱스토어에 새로 나온 생산성 앱이에요. 사용자를 대신해 직접 행동하는 AI 에이전트입니다."


# ---------- 키 없는 경로: 원문 본문에서 뽑은 카드 ----------

BODY = [
    ("p", "김테스트 기자 test@example.com 입력 2026.12.07 10:00"),
    ("p", "카카오는 카카오톡에 AI 대화 요약 기능을 추가했다고 7일 밝혔다. 읽지 않은 메시지가 많은 방에서 핵심만 볼 수 있다."),
    ("p", "요약은 카카오의 자체 언어모델 카나나가 만든다. 이번 업데이트로 PC 버전에서도 같은 기능을 쓸 수 있게 됐다."),
    ("p", "ⓒ 테스트뉴스. 무단 전재 및 재배포 금지"),
]


def test_fallback_news_uses_body_blocks_and_cleans_title():
    it = item("app_update", 1, summary="피드 요약.", blocks=BODY)
    it.title = "[단독] 카카오톡, 대화 요약 기능 추가"
    c = S.fallback_card(it)
    assert c.title == "카카오톡, 대화 요약 기능 추가"
    assert c.summary[0].startswith("카카오는 카카오톡에 AI 대화 요약")
    assert len(c.summary) == 3 and sum(map(len, c.summary)) <= 250
    assert c.changed == "이번 업데이트로 PC 버전에서도 같은 기능을 쓸 수 있게 됐다."
    assert c.tech is None and c.domain is None and c.why is None and not c.terms
    assert "blocks" not in c.to_dict()


def test_fallback_news_falls_back_to_feed_summary_when_body_has_nothing():
    long_summary = "토스가 송금 화면에 AI 사기 탐지 알림을 새로 추가했다고 밝혔다. 의심 계좌로 보내면 바로 경고가 뜬다."
    c = S.fallback_card(item("ai", 1, summary=long_summary, blocks=[("p", "등록일 2026.12.07")]))
    assert c.summary == ["토스가 송금 화면에 AI 사기 탐지 알림을 새로 추가했다고 밝혔다.", "의심 계좌로 보내면 바로 경고가 뜬다."]


def test_fallback_adoption_fills_company_lead_and_blocks():
    blocks = [
        ("p", "이 글에서는 LLM 에이전트로 결제 오류 대응을 자동화한 경험을 공유합니다."),
        ("p", "그동안 오류 원인을 찾으려면 로그를 수작업으로 뒤져야 해서 시간이 오래 걸렸습니다."),
        ("p", "그래서 사내 문서를 임베딩해 검색하는 RAG 파이프라인을 구축했습니다."),
        ("p", "그 결과 오류 대응 시간이 평균 40% 단축됐습니다."),
    ]
    it = item("adoption", 1, blocks=blocks)
    it.source = "카카오페이 테크"
    c = S.fallback_card(it)
    assert c.company == "카카오페이"
    assert c.lead.startswith("이 글에서는 LLM 에이전트로")
    assert "수작업" in c.problem and "RAG" in c.tech and "40%" in c.result


def test_fallback_adoption_google_news_company_from_title():
    it = item("adoption", 1, summary="", via="adoption_news", supplement=True)
    it.title = "현대차, 공장에 AI 비전 검사 도입"
    it.source = "조선비즈"
    c = S.fallback_card(it)
    assert c.company == "현대차" and c.problem is None and c.result is None


def test_fallback_pm_points_from_list_items():
    blocks = [("p", "기획자는 매일 결정을 내린다고 생각합니다."), ("item", "문제를 먼저 정의한다"),
              ("item", "지표로 우선순위를 정한다"), ("item", "작게 실험하고 배운다")]
    c = S.fallback_card(item("pm", 1, blocks=blocks))
    assert c.points == ["문제를 먼저 정의한다", "지표로 우선순위를 정한다", "작게 실험하고 배운다"]


def test_fallback_new_apps_one_liner_strips_decoration():
    c = S.fallback_card(store_item(summary="(NEW) ★ 출시 기념 이벤트!\n✨ 사진 한 장으로 칼로리를 알려 주는 식단 기록 앱입니다."))
    assert c.one_liner == "사진 한 장으로 칼로리를 알려 주는 식단 기록 앱입니다."


def test_try_today_reason_template_without_llm():
    r = S.build_section("new_apps", [store_item(1)], None, limit=7)
    t = S.pick_try_today(r.cards, None)
    assert t["reason"] == "앱스토어에 새로 나온 생산성 앱이에요. 사용자를 대신해 직접 행동하는 AI 에이전트입니다."
    r2 = S.build_section("new_apps", [store_item(2, trend="12계단 상승", genre="")], None, limit=7)
    assert S.pick_try_today(r2.cards, None)["reason"].startswith("인기 순위가 12계단 오른 앱이에요.")
    r3 = S.build_section("new_apps", [store_item(3, trend="순위 새로 진입")], None, limit=7)
    assert S.pick_try_today(r3.cards, None)["reason"].startswith("오늘 인기 순위에 새로 들어온 생산성 앱이에요.")


def test_fallback_adoption_summary_uses_picked_fields_not_greeting():
    blocks = [("p", "안녕하세요, 당근 모바일실 개발자 루크입니다."),
              ("p", "이 글에서는 에이전트가 앱을 기기에서 확인하고 디버깅하도록 돕는 도구를 소개해요.")]
    c = S.fallback_card(item("adoption", 1, blocks=blocks))
    assert c.summary == ["이 글에서는 에이전트가 앱을 기기에서 확인하고 디버깅하도록 돕는 도구를 소개해요."]
