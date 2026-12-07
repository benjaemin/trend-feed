"""중복 제거: 같은 URL, 같은 소식(비슷한 제목·첫 문장)을 한 소식으로 묶는다."""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qsl, urlencode, urlsplit

from trendfeed.models import Item

JACCARD_MIN = 0.6
# 같은 소식으로 볼 시간 간격과 공유 단어 수 (임시값, docs/REVIEW.md)
STORY_WINDOW = timedelta(hours=72)
TITLE_SHARED_MIN = 2   # 제목끼리 드문 단어를 이만큼 공유
TEXT_SHARED_MIN = 3    # 같은 출처끼리는 제목+첫 문장에서 이만큼 더 공유해야 묶는다
COMMON_DF_RATIO = 0.03  # 섹션 글의 3% 넘게 나오는 단어는 흔한 단어로 본다

_TOKEN_RE = re.compile(r"[0-9a-z가-힣]+")
_SENT_RE = re.compile(r"(?<=[.!?。])\s+")
_TRACKING = ("utm_", "fbclid", "gclid", "ref", "mc_cid", "mc_eid", "cmpid")

# 소식을 가리지 못하는 말: 기능어, 기사 상투어, 이 피드에서 늘 나오는 낱말
_STOPWORDS = frozenset("""
a an the and or but of to in on for with at by from as is are was were be been being it its this that these those
he she they we you i his her their our your my me him them us not no yes so than then there here what which who whom
whose when where why how all any some more most much many new now just also about after before over under into out up
down off again still only very can could will would should may might must do does did done has have had having says
said say get gets got make makes made one two three first last year years week day days today time via amid while if
because per vs like less other own same such too each every since until let lets way ways need needs use uses using
used want wants here's what's don't doesn't isn't aren't can't won't s t re ll ve d m
expand expands expanded bring brings bringing brought release released date dates report reports reportedly
announce announces announced launch launches launched adds add added introduces introduce
app apps iphone ipad ios ipados android apple google users user update updates feature features ai model models
openai chatgpt company ceo tech data people
것 것으로 것을 있다 있음 있는 있도록 없다 등 및 위해 위한 통해 대한 대해 따라 함께 가운데 이후 이번 지난 오는 올해 내년
공개 공개했다 발표 발표했다 출시 출시했다 선보였다 밝혔다 나섰다 했다 한다 하는 했다고 전했다 지원 지원하는 기반
활용 활용해 활용한 추진 도입 앱 인공지능 모델 모델을 서비스 기업 미국 국내 중국
""".split())


def normalize_url(url: str) -> str:
    """대소문자·끝 슬래시·추적용 쿼리만 지운다. 글을 가리는 쿼리(?idxno=)는 남긴다."""
    p = urlsplit(url.strip())
    path = p.path.rstrip("/")
    q = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
         if not k.lower().startswith(_TRACKING)]
    base = f"{p.scheme.lower()}://{p.netloc.lower()}{path}"
    return base + (f"?{urlencode(sorted(q))}" if q else "")


def title_tokens(title: str) -> set[str]:
    return set(_TOKEN_RE.findall((title or "").lower()))


def content_tokens(text: str) -> set[str]:
    return {t for t in _TOKEN_RE.findall((text or "").lower()) if len(t) > 1 and t not in _STOPWORDS}


def first_sentence(text: str) -> str:
    text = (text or "").strip()
    return _SENT_RE.split(text, 1)[0] if text else ""


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _pub_key(item: Item):
    d = _aware(item.published)
    return (d is None, d or datetime.max.replace(tzinfo=timezone.utc))


def _near(a: Item, b: Item) -> bool:
    pa, pb = _aware(a.published), _aware(b.published)
    return pa is None or pb is None or abs(pa - pb) <= STORY_WINDOW


def same_story(a: dict, b: dict, common: set[str]) -> bool:
    """제목에서 드문 단어를 2개 이상 공유하면 같은 소식.
    같은 출처끼리는(연재·번역본이 아닌 한 다른 글이 많다) 제목+첫 문장에서 3개 이상을 더 요구한다."""
    if not _near(a["item"], b["item"]):
        return False
    tt = (a["title"] & b["title"]) - common
    if len(tt) < TITLE_SHARED_MIN:
        return False
    if a["item"].source != b["item"].source:
        return True
    return len((a["text"] & b["text"]) - common) >= TEXT_SHARED_MIN


def _features(it: Item) -> dict:
    return {"item": it, "title": content_tokens(it.title),
            "text": content_tokens(f"{it.title} {first_sentence(it.summary)}"),
            "raw": title_tokens(it.title)}


def dedup(items: list[Item]) -> list[Item]:
    """섹션 안에서 묶는다. 대표는 가장 먼저 발행된 글, 출처는 extra["sources"], 개수는 extra["coverage"]."""
    feats = [_features(it) for it in items]
    # 섹션마다 흔한 단어(여러 글에 두루 나오는 말)는 같은 소식의 근거로 쓰지 않는다
    common: dict[str, set[str]] = {}
    for sec in {it.section for it in items}:
        fs = [f for f in feats if f["item"].section == sec]
        df = Counter(t for f in fs for t in f["text"])
        cap = max(4, int(len(fs) * COMMON_DF_RATIO))
        common[sec] = {t for t, n in df.items() if n > cap}

    groups: list[dict] = []
    for f in feats:
        it = f["item"]
        nurl = normalize_url(it.url)
        hit = None
        for g in groups:
            if g["section"] != it.section:
                continue
            if (nurl in g["urls"]
                    or any(jaccard(f["raw"], m["raw"]) >= JACCARD_MIN for m in g["members"])
                    or any(same_story(f, m, common[it.section]) for m in g["members"])):
                hit = g
                break
        if hit is None:
            groups.append({"section": it.section, "urls": {nurl}, "members": [f]})
        else:
            hit["urls"].add(nurl)
            hit["members"].append(f)
    out: list[Item] = []
    for g in groups:
        members = [m["item"] for m in g["members"]]
        rep = min(members, key=_pub_key)  # min은 안정적이라 동률이면 먼저 들어온 글
        sources: list[str] = []
        for m in members:
            for s in (m.extra.get("sources") or [m.source]):
                if s not in sources:
                    sources.append(s)
        extra = dict(rep.extra)
        extra["sources"] = sources
        extra["coverage"] = len(sources)
        out.append(replace(rep, extra=extra))
    return out
