"""카드 글 만들기. 기본은 키 없이 원문 본문에서 뽑는다(extract.py).
Gemini 키가 있으면 선택적으로 LLM 요약으로 덮어쓴다. 호출이 실패하면 뽑은 글을 그대로 쓴다."""
from __future__ import annotations

import json
import os
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

import requests

from . import extract as X
from .classify import is_question
from .models import Card, Item, card_id, clean_text
from .sources.apps import LABEL_NEW_ENTRY, LABEL_NEW_RELEASE

PROMPT_DIR = Path(__file__).parent / "prompts"
API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
DEFAULT_MODEL = "gemini-2.5-flash"
INPUT_SUMMARY_MAX = 600
ONE_LINER_MIN = 15  # 신규 앱 대체 한 줄: "피클을 소개합니다."처럼 짧은 첫 문장은 건너뛴다(임시값)
# 다시 시도: 429(쿼터)·5xx·시간 초과만, 최대 MAX_RETRIES번(임시값)
MAX_RETRIES = 2
RETRY_BACKOFF = 20       # 초. 두 번째는 2배
RETRY_AFTER_MAX = 60     # Retry-After가 이보다 길면 이만큼만 기다린다
RETRY_STATUS = {429, 500, 502, 503, 504}
_SENT_RE = re.compile(r"(?<=[.!。])\s+")


class GeminiClient:
    def __init__(self, api_key: str, model: str = DEFAULT_MODEL, *, post=None, sleep=time.sleep,
                 clock=time.monotonic, min_interval: float = 4.0, timeout: float = 120):
        self._key = api_key
        self.model = model
        self._post = post or requests.post
        self._sleep = sleep
        self._clock = clock
        self.min_interval = min_interval
        self.timeout = timeout
        self._last: float | None = None
        self.exhausted = False  # 다시 시도해도 429면 그날 쿼터가 바닥난 것으로 본다

    @classmethod
    def from_env(cls) -> "GeminiClient | None":
        key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not key:
            return None
        return cls(key, os.environ.get("GEMINI_MODEL", "").strip() or DEFAULT_MODEL)

    def __repr__(self) -> str:  # 키를 노출하지 않는다
        return f"GeminiClient(model={self.model!r})"

    def _wait(self, r) -> float:
        ra = (getattr(r, "headers", None) or {}).get("Retry-After")
        try:
            return min(float(ra), RETRY_AFTER_MAX)
        except (TypeError, ValueError):
            return 0.0

    def generate_json(self, prompt: str):
        if self.exhausted:
            raise RuntimeError("gemini quota exhausted earlier in this run")
        if self._last is not None:
            wait = self.min_interval - (self._clock() - self._last)
            if wait > 0:
                self._sleep(wait)
        body = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.3},
        }
        for attempt in range(MAX_RETRIES + 1):
            self._last = self._clock()
            last_try = attempt == MAX_RETRIES
            backoff = RETRY_BACKOFF * (2 ** attempt)
            try:
                r = self._post(API_URL.format(model=self.model), json=body, timeout=self.timeout,
                               headers={"x-goog-api-key": self._key, "Content-Type": "application/json"})
            except (requests.Timeout, requests.ConnectionError) as e:
                if last_try:
                    raise
                print(f"[gemini] {type(e).__name__}, retry {attempt + 1}/{MAX_RETRIES} in {backoff}s",
                      file=sys.stderr)
                self._sleep(backoff)
                continue
            status = getattr(r, "status_code", 200)
            if status in RETRY_STATUS:
                if last_try:
                    if status == 429:
                        self.exhausted = True
                    r.raise_for_status()
                wait = self._wait(r) or backoff
                print(f"[gemini] HTTP {status}, retry {attempt + 1}/{MAX_RETRIES} in {wait:g}s", file=sys.stderr)
                self._sleep(wait)
                continue
            r.raise_for_status()
            text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(text)
        raise RuntimeError("unreachable")


# ---------- 문장·필드 도우미 ----------

def _sentences(text: str) -> list[str]:
    out: list[str] = []
    for line in (text or "").splitlines():
        line = clean_text(line)
        if line:
            out.extend(s.strip() for s in _SENT_RE.split(line) if s.strip())
    return out


def _title(s, fallback: str) -> str:
    """LLM 제목이 비었거나 질문형이면 원제목을 쓴다. 원제목의 '?'는 떼지 않는다
    (떼면 '…계신가요'처럼 질문인데 어색한 제목이 된다)."""
    t = clean_text(s) if isinstance(s, str) else ""
    if not t or is_question(t):
        t = clean_text(fallback)
    return t or "제목 없음"


def _str(v) -> str | None:
    if not isinstance(v, str):
        return None
    v = clean_text(v)
    return v or None


def _str_list(v, n: int | None = None) -> list[str] | None:
    if not isinstance(v, list):
        return None
    out = [x for x in (_str(i) for i in v) if x]
    if n:
        out = out[:n]
    return out or None


def _terms(v) -> list[dict] | None:
    if not isinstance(v, list):
        return None
    out = []
    for t in v:
        if isinstance(t, dict) and _str(t.get("term")) and _str(t.get("desc")):
            out.append({"term": _str(t["term"]), "desc": _str(t["desc"])})
    return out[:3]


# ---------- 카드 만들기 ----------

def _first(*options):
    """먼저 값이 있는 것을 돌려준다(원문 본문 -> 피드 요약 -> 단순 문장 나누기 순)."""
    return next((o for o in options if o), options[-1] if options else None)


def fallback_card(item: Item) -> Card:
    """LLM 없이 원문만으로 만든 카드. 원문 본문(extra["blocks"])에서 뽑고, 없으면 피드 요약에서 뽑는다."""
    ex = item.extra or {}
    sents = _sentences(item.summary)
    body = ex.get("blocks") or []
    feed = X.blocks_from_text(item.summary)
    title = X.clean_title(item.title, item.source)
    c = Card(
        id=card_id(item.url), section=item.section, title=_title(title, title),
        url=item.url, source=item.source,
        published=item.published.isoformat() if item.published else None,
        image=ex.get("image") or None, tags=[], backfill=bool(ex.get("backfill")),
    )
    sec = item.section
    if sec in ("ai", "app_update"):
        c.summary = _first(X.news_summary(body, title), X.news_summary(feed, title), sents[:3])
        if sec == "app_update":
            c.changed = X.changed_sentence(body, exclude=c.summary) or X.changed_sentence(feed, exclude=c.summary)
    elif sec == "new_apps":
        c.icon = ex.get("icon") or None
        c.one_liner = X.app_one_liner(item.summary) or next(
            (s for s in sents if len(s) >= ONE_LINER_MIN), sents[0] if sents else "")
        c.trend = ex.get("trend") or None
        c.genre = ex.get("genre") or None
    elif sec == "adoption":
        c.company = X.company_from(item.source, title, ex.get("via"))
        f = X.story_fields(body, title)
        if not f["lead"]:
            f = X.story_fields(feed, title)
        c.lead = f["lead"] or (" ".join(sents[:2]) or None)
        c.problem, c.tech, c.result = f["problem"], f["tech"], f["result"]
        # 요약(검색·리드 대체용)은 뽑은 칸을 그대로 쓴다. 블로그 첫 문장은 인사·자기소개인 경우가 많다
        picked = [x for x in (f["lead"], f["problem"], f["result"]) if x]
        c.summary = picked or _first(X.news_summary(body, title), X.news_summary(feed, title), sents[:3])
    elif sec == "pm":
        c.summary = _first(X.news_summary(body, title), X.news_summary(feed, title), sents[:3])
        c.author = item.source
        c.org = item.source
        c.points = _first(X.pm_points(body, title), X.pm_points(feed, title), sents[:3])
    return c


def _apply(c: Card, r: dict, item: Item) -> Card:
    c.title = _title(r.get("title"), item.title)
    tags = _str_list(r.get("tags"), 5)
    if tags:
        c.tags = tags
    sec = c.section

    def put(attr, v):
        if v:
            setattr(c, attr, v)

    if sec in ("ai", "app_update"):
        put("summary", _str_list(r.get("summary"), 3))
    if sec == "ai":
        put("why", _str(r.get("why")))
        t = _terms(r.get("terms"))
        if t is not None:
            c.terms = t
    elif sec == "app_update":
        for k in ("changed", "tech", "domain"):
            put(k, _str(r.get(k)))
    elif sec == "new_apps":
        put("one_liner", _str(r.get("one_liner")))
        put("why_hot", _str(r.get("why_hot")))
    elif sec == "adoption":
        for k in ("company", "problem", "tech", "result", "lead"):
            put(k, _str(r.get(k)))
    elif sec == "pm":
        for k in ("author", "org"):
            put(k, _str(r.get(k)))
        put("points", _str_list(r.get("points"), 3))
    return c


def _load_prompt(name: str, items_json: str) -> str:
    return (PROMPT_DIR / f"{name}.txt").read_text(encoding="utf-8").replace("{{ITEMS}}", items_json)


def _payload(items: list[Item]) -> str:
    rows = []
    for i, it in enumerate(items):
        row = {"idx": i, "title": clean_text(it.title), "source": it.source, "url": it.url,
               "summary": clean_text(it.summary)[:INPUT_SUMMARY_MAX]}
        if it.section == "new_apps":  # 고른 이유와 장르는 주어진 값이다(모델이 바꾸지 않는다)
            for k in ("trend", "genre"):
                if it.extra.get(k):
                    row[k] = it.extra[k]
        rows.append(row)
    return json.dumps(rows, ensure_ascii=False, indent=1)


def _by_idx(resp) -> dict[int, dict]:
    if isinstance(resp, dict):
        resp = next((v for v in resp.values() if isinstance(v, list)), None)
    if not isinstance(resp, list):
        return {}
    out = {}
    for r in resp:
        if isinstance(r, dict) and isinstance(r.get("idx"), int) and not isinstance(r["idx"], bool):
            out.setdefault(r["idx"], r)
    return out


def _log_fallback(where: str, exc: Exception) -> None:
    """대체 경로로 넘어간 이유를 한 줄로 남긴다. 키·URL은 쓰지 않는다."""
    status = getattr(getattr(exc, "response", None), "status_code", None)
    extra = f" HTTP {status}" if status else ""
    print(f"[summarize] {where}: fallback ({type(exc).__name__}{extra})", file=sys.stderr)


def _request(section: str, items: list[Item], client):
    """섹션 하나를 한 번 호출한다. 실패하면 None(로그는 한 줄)."""
    try:
        return _by_idx(client.generate_json(_load_prompt(section, _payload(items))))
    except Exception as e:  # noqa: BLE001
        _log_fallback(section, e)
        return None


def summarize_section(section: str, items: list[Item], client=None) -> list[Card]:
    """거르지 않고 모든 글을 카드로 만든다(build_section이 거르고 자른다)."""
    cards = [fallback_card(it) for it in items]
    for i, c in enumerate(cards):
        if section == "new_apps":
            c.rank = i + 1
    if not items or client is None:
        return cards
    mapped = _request(section, items, client) or {}
    for i, (c, it) in enumerate(zip(cards, items)):
        if i in mapped:
            _apply(c, mapped[i], it)
    return cards


# ---------- C2/C3: 요약 호출 안에서 범위·중복 거르기 ----------

REJECT_REASONS = ("off_topic", "not_app_feature", "desktop_only", "dev_tool", "duplicate")


@dataclass
class SectionResult:
    cards: list[Card]                      # 피드에 넣을 카드(limit개 이하, 순위 순서)
    used: list[Item]                       # cards의 원본
    rejected: list[tuple[Item, str]] = field(default_factory=list)  # LLM이 거른 글과 이유
    leftover: list[Item] = field(default_factory=list)              # 통과했지만 limit을 넘어 남은 글
    fell_back: bool = False                # 키가 있는데 LLM 요약을 못 썼다


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def screen(mapped: dict[int, dict], n: int) -> dict[int, str] | None:
    """LLM의 keep/reject/dup_of를 검사해 {버릴 idx: 이유}를 돌려준다.
    응답이 미덥지 않으면(절반도 안 옴, 3개 이상인데 전부 버림) None -> 규칙 결과를 그대로 쓴다."""
    if n == 0 or len(mapped) * 2 < n:
        return None
    drop: dict[int, str] = {}
    for i, r in mapped.items():
        if not 0 <= i < n:
            continue
        if r.get("keep") is False:
            why = r.get("reject")
            drop[i] = why if why in REJECT_REASONS else "other"
    for i, r in sorted(mapped.items()):
        j = r.get("dup_of")
        if not (0 <= i < n) or i in drop or not _is_int(j) or not 0 <= j < n or j == i or j in drop:
            continue
        drop[max(i, j)] = "duplicate"  # 같은 소식이면 순위가 높은(앞선) 글을 남긴다
    if n >= 3 and len(drop) == n:
        return None
    return drop


def build_section(section: str, items: list[Item], client, limit: int) -> SectionResult:
    """요약하고(키가 있으면 같은 호출로 거르고) 순위 순서대로 limit개만 남긴다."""
    cards = [fallback_card(it) for it in items]
    drop: dict[int, str] = {}
    fell_back = False
    if items and client is not None:
        mapped = _request(section, items, client)
        if not mapped:
            fell_back = True
            if mapped is not None:
                print(f"[summarize] {section}: fallback (empty or malformed response)", file=sys.stderr)
        else:
            for i, (c, it) in enumerate(zip(cards, items)):
                if i in mapped:
                    _apply(c, mapped[i], it)
            checked = screen(mapped, len(items))
            if checked is None:
                print(f"[summarize] {section}: screen ignored (malformed)", file=sys.stderr)
            else:
                drop = checked
    keep = [i for i in range(len(items)) if i not in drop]
    take, rest = keep[:limit], keep[limit:]
    if section == "new_apps":  # 거른 자리를 남는 후보가 채워도 새로 나온 앱 묶음을 앞에 둔다(안정 정렬)
        take.sort(key=lambda i: items[i].extra.get("trend") != LABEL_NEW_RELEASE)
    out = [cards[i] for i in take]
    if section == "new_apps":
        for rank, c in enumerate(out, start=1):
            c.rank = rank
    if drop:
        print(f"[summarize] {section}: screened out {len(drop)} "
              f"({', '.join(sorted(set(drop.values())))})", file=sys.stderr)
    return SectionResult(cards=out, used=[items[i] for i in take],
                         rejected=[(items[i], drop[i]) for i in sorted(drop)],
                         leftover=[items[i] for i in rest], fell_back=fell_back)


# ---------- 오늘 써볼 것 ----------

_RISE_RE = re.compile(r"^(\d+)계단 상승$")


def _try_reason(c: Card) -> str:
    """LLM 없이 쓰는 '오늘 써볼 것' 이유: 고른 이유(trend) + 장르 + 한 줄 소개."""
    first = ((c.one_liner or "") or (c.summary[0] if c.summary else "")).strip()
    kind = f"{c.genre} 앱" if c.genre else "앱"
    trend = c.trend or ""
    m = _RISE_RE.match(trend)
    if trend == LABEL_NEW_RELEASE:
        head = f"앱스토어에 새로 나온 {kind}이에요."
    elif trend == LABEL_NEW_ENTRY:
        head = f"오늘 인기 순위에 새로 들어온 {kind}이에요."
    elif m:
        head = f"인기 순위가 {m.group(1)}계단 오른 {kind}이에요."
    else:
        return first or c.title
    return f"{head} {first}".strip()


def _try_dict(c: Card, name=None, reason=None) -> dict:
    return {"name": name or c.title, "icon": c.icon, "reason": reason or _try_reason(c),
            "link": c.url, "card_id": c.id}


APP_LINK_HOSTS = ("apps.apple.com", "play.google.com")


def _is_app_link(url: str) -> bool:
    host = (urlparse(url or "").hostname or "").lower()
    return any(host == h or host.endswith("." + h) for h in APP_LINK_HOSTS)


def pick_try_today(cards: list[Card], client=None) -> dict | None:
    """후보는 신규 앱과, 링크가 앱스토어인 앱 소식뿐이다(기사로 가는 '써보기'를 막는다)."""
    apps = [c for c in cards if c.section == "new_apps"
            or (c.section == "app_update" and _is_app_link(c.url))]
    if not apps:
        return None
    new = [c for c in apps if c.section == "new_apps"]
    top = min(new, key=lambda c: c.rank if c.rank is not None else 10**6) if new else apps[0]
    if client is not None:
        try:
            payload = json.dumps([
                {"idx": i, "title": c.title, "one_liner": c.one_liner or "",
                 "summary": " ".join(c.summary or [])[:INPUT_SUMMARY_MAX], "source": c.source}
                for i, c in enumerate(apps)
            ], ensure_ascii=False, indent=1)
            r = client.generate_json(_load_prompt("try_today", payload))
            if isinstance(r, list) and r:
                r = r[0]
            idx = r.get("idx") if isinstance(r, dict) else None
            if isinstance(idx, int) and not isinstance(idx, bool) and 0 <= idx < len(apps):
                reason = _str(r.get("reason"))
                if reason and "?" not in reason:
                    return _try_dict(apps[idx], _str(r.get("name")), reason)
        except Exception as e:  # noqa: BLE001
            _log_fallback("try_today", e)
    return _try_dict(top)
