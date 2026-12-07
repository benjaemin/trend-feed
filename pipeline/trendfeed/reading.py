"""오늘의 읽을거리(설계 docs/specs/2026-12-07-reading-learn-design.md).

하루 최대 2장, 규칙으로만 고른다(LLM에 보내지 않는다. Gemini 키가 있어도 같다).
- 기초(kind="basic"): data/reading_basics.json에서 아직 안 보여 준 첫 글. 같은 날 다시 돌리면 같은 글.
  목록 순서는 tools/build_reading_basics.py가 정한다(기획 -> AI -> 개발로 돌림). 다 쓰면 기초 없음.
- 새 글(kind="fresh"): 그날 수집한 글 중 다른 섹션에 뽑히지 않은 설명형 글 하나.
  설명형 = 제목이 설명 꼴(가이드·기초·작성법·~란 무엇 …) + data/reading_topics.json 주제 낱말에 맞음.
  뉴스 속보·투자·정책·소식 모음과 구글 뉴스 보충 글은 뺀다. 덜 나온 주제 먼저, 같으면 최신.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from trendfeed.history import History, to_utc
from trendfeed.models import Card, Item, card_id

DATA = Path(__file__).parent / "data"
BASICS_PATH = DATA / "reading_basics.json"
TOPICS_PATH = DATA / "reading_topics.json"
SECTION = "reading"
SUMMARY_CHARS = 300  # 주제 낱말을 찾을 때 요약 앞부분만 본다

# 제목이 설명 꼴인지. '~란'은 '논란·혼란'과 헷갈리지 않게 뒤에 '?'·'무엇' 등이 오거나 제목 끝일 때만 본다.
_EXPLAINER_RE = re.compile(
    r"(?<![논혼반범])(?:이)?란(?:\s*\?|\s+(?:무엇|뭘까|뭔가|뭐야|뭐지|어떤)|\s*$)"
    r"|가이드|기초|입문|정리|작성법|(?:하는|만드는|쓰는|읽는)\s?(?:법|방법)|개념|원리|이해(?:하기|하는|하자)?"
    r"|A\s?to\s?Z|(?<!\d)101(?!\d)|체크리스트|실전|노하우|톺아보기|알아보기|시작하기|핵심 정리|총정리",
    re.I,
)
# 뉴스 속보·투자·정책·소식 모음은 설명 꼴이어도 뺀다(임시값)
_EXCLUDE_RE = re.compile(
    r"속보|단독|투자\s?유치|시리즈\s?[A-F](?![A-Za-z])|[억조]\s?원|억\s?달러|주가|상장|IPO|"
    r"인수(?!\s?(?:조건|기준|테스트))|합병|정부|장관|국회|대통령|과기정통부|법안|시행령|선거|"
    r"뉴스|소식|동향|주간|위클리|브리핑|라운드업|출시",
    re.I,
)
_ASCII_RE = re.compile(r"[A-Za-z0-9]")


def load_basics(path=None) -> list[dict]:
    p = Path(path or BASICS_PATH)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def load_topics(path=None) -> list[dict]:
    p = Path(path or TOPICS_PATH)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def topic_meta(basics: list[dict]) -> dict[tuple[str, str], tuple[int, int]]:
    """(분야, 주제) -> (분야 안 주제 순번, 분야 주제 수). 기초 카드의 '기획 기초 3/15 주제' 줄에 쓴다."""
    by_track: dict[str, dict[int, str]] = {}
    for b in basics:
        by_track.setdefault(b["track"], {}).setdefault(int(b["topic_no"]), b["topic"])
    out: dict[tuple[str, str], tuple[int, int]] = {}
    for track, topics in by_track.items():
        nos = sorted(topics)
        for i, n in enumerate(nos, start=1):
            out[(track, topics[n])] = (i, len(nos))
    return out


# ---------- 기초 ----------

def pick_basic(basics: list[dict], history: History, today: date) -> dict | None:
    t = today.isoformat()
    for b in basics:  # 같은 날 재실행: 오늘 고른 글을 다시 쓴다
        if history.reading_shown.get(b["id"]) == t:
            return b
    return next((b for b in basics if b["id"] not in history.reading_shown), None)


def basic_card(b: dict, meta: dict) -> Card:
    no, total = meta.get((b["track"], b["topic"]), (None, None))
    return Card(id=b["id"], section=SECTION, title=b["title"], url=b["url"], source=b["source"],
                published=b.get("published") or None, image=None, tags=[],
                kind="basic", track=b["track"], topic=b["topic"], topic_no=no, topic_total=total,
                learn=(b.get("learn") or None))


# ---------- 새 글 ----------

def is_explainer(title: str) -> bool:
    return bool(_EXPLAINER_RE.search(title or ""))


def _kw_re(kw: str) -> re.Pattern:
    body = re.escape(kw)
    if _ASCII_RE.match(kw[0]):
        body = r"(?<![A-Za-z0-9])" + body
    if _ASCII_RE.match(kw[-1]):
        body += r"(?![A-Za-z0-9])"
    return re.compile(body, re.I)


_KW_CACHE: dict[str, re.Pattern] = {}


def _hit(kw: str, text: str) -> bool:
    rx = _KW_CACHE.get(kw)
    if rx is None:
        rx = _KW_CACHE[kw] = _kw_re(kw)
    return bool(rx.search(text))


def classify(item: Item, topics: list[dict]) -> dict | None:
    """설명형 글이면 {"track", "topic"}을, 아니면 None. 주제는 낱말 점수(제목 2점, 요약 1점)가 가장 높은 것."""
    title = item.title or ""
    if item.section == "new_apps" or item.extra.get("supplement"):
        return None
    if not is_explainer(title) or _EXCLUDE_RE.search(title):
        return None
    summary = (item.summary or "")[:SUMMARY_CHARS]
    best, best_key = None, None
    for i, t in enumerate(topics):
        hits_t = [k for k in t.get("keywords", []) if _hit(k, title)]
        hits_s = [k for k in t.get("keywords", []) if k not in hits_t and _hit(k, summary)]
        score = 2 * len(hits_t) + len(hits_s)
        if score < 2:  # 제목에 하나, 또는 요약에 둘 이상
            continue
        key = (score, max(len(k) for k in hits_t + hits_s), -i)
        if best_key is None or key > best_key:
            best, best_key = t, key
    return {"track": best["track"], "topic": best["topic"]} if best else None


def topic_counts(history: History, basics: list[dict]) -> Counter:
    """주제별로 지금까지 나온 횟수: 새 글 + 보여 준 기초 글."""
    c: Counter = Counter(v.get("topic") for v in history.reading_fresh.values() if isinstance(v, dict))
    by_id = {b["id"]: b["topic"] for b in basics}
    c.update(by_id[i] for i in history.reading_shown if i in by_id)
    return c


def _recency(it: Item) -> float:
    pub = to_utc(it.published)
    return pub.timestamp() if pub else -math.inf


def pick_fresh(fresh: dict[str, list[Item]], selected: dict[str, list[Item]], history: History,
               topics: list[dict], basics: list[dict]) -> tuple[Item, dict] | None:
    taken = {card_id(it.url) for items in selected.values() for it in items}
    counts = topic_counts(history, basics)
    seen: set[str] = set()
    cands: list[tuple[Item, dict]] = []
    for items in fresh.values():
        for it in items:
            cid = card_id(it.url)
            if cid in seen or cid in taken or cid in history.shown:
                continue
            seen.add(cid)
            cls = classify(it, topics)
            if cls:
                cands.append((it, cls))
    if not cands:
        return None
    return min(cands, key=lambda x: (counts.get(x[1]["topic"], 0), -_recency(x[0])))


def fresh_card(it: Item, cls: dict) -> Card:
    from trendfeed.extract import clean_title  # 말머리·' - 출처' 떼기(뉴스 카드와 같게)
    return Card(id=card_id(it.url), section=SECTION, title=clean_title(it.title, it.source) or it.title,
                url=it.url, source=it.source,
                published=it.published.isoformat() if it.published else None, image=None, tags=[],
                kind="fresh", track=cls["track"], topic=cls["topic"])


# ---------- 묶음 ----------

@dataclass
class ReadingPick:
    basic: dict | None = None
    fresh: tuple[Item, dict] | None = None
    cards: list[Card] = field(default_factory=list)
    basics: list[dict] = field(default_factory=list)  # 고를 때 쓴 기초 목록(점검의 재고 계산용)


def pick_reading(fresh: dict[str, list[Item]], selected: dict[str, list[Item]], history: History, today: date,
                 basics: list[dict] | None = None, topics: list[dict] | None = None) -> ReadingPick:
    basics = load_basics() if basics is None else basics
    topics = load_topics() if topics is None else topics
    b = pick_basic(basics, history, today)
    f = pick_fresh(fresh, selected, history, topics, basics)
    cards = []
    if b:
        cards.append(basic_card(b, topic_meta(basics)))
    if f and not (b and card_id(f[0].url) == b["id"]):
        cards.append(fresh_card(*f))
    else:
        f = None
    return ReadingPick(basic=b, fresh=f, cards=cards, basics=basics)


def settle_reading(history: History, pick: ReadingPick, today: date) -> None:
    t = today.isoformat()
    if pick.basic:
        history.reading_shown[pick.basic["id"]] = t
    if pick.fresh:
        it, cls = pick.fresh
        cid = card_id(it.url)
        history.shown[cid] = t  # 내일 다른 섹션·보충에서 다시 고르지 않는다
        history.reading_fresh[cid] = {"date": t, "topic": cls["topic"]}
