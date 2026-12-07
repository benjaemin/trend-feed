"""피드 JSON 검증. 오류 문자열 목록을 돌려주고, 비어 있으면 유효하다."""
from __future__ import annotations

import re

from .models import FEED_ORDER

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_MARKUP_RE = re.compile(r"<[^>]*>|&(?:#\d+|#x[0-9a-fA-F]+|[A-Za-z]+);")
_TRY_FIELDS = ("name", "reason", "link", "card_id")
_STR_FIELDS = ("id", "section", "title", "url", "source")


def _validate_card(card, sec_id: str, where: str, seen_ids: set, errors: list) -> None:
    if not isinstance(card, dict):
        errors.append(f"{where}: card must be an object")
        return
    for f in _STR_FIELDS:
        v = card.get(f)
        if not isinstance(v, str) or not v.strip():
            errors.append(f"{where}.{f}: required non-empty string")
    for f in ("title", "source"):
        v = card.get(f)
        if isinstance(v, str) and _MARKUP_RE.search(v):
            errors.append(f"{where}.{f}: must be plain text (HTML found)")
    url = card.get("url")
    if isinstance(url, str) and url.strip() and not url.startswith("http"):
        errors.append(f"{where}.url: must start with http")
    if isinstance(card.get("section"), str) and card["section"] != sec_id:
        errors.append(f"{where}.section: '{card['section']}' != parent section '{sec_id}'")
    cid = card.get("id")
    if isinstance(cid, str) and cid:
        if cid in seen_ids:
            errors.append(f"{where}.id: duplicate card id '{cid}'")
        seen_ids.add(cid)
    if "published" not in card or not (card["published"] is None or isinstance(card["published"], str)):
        errors.append(f"{where}.published: must be ISO string or null")
    if "image" not in card or not (card["image"] is None or isinstance(card["image"], str)):
        errors.append(f"{where}.image: must be string or null")
    tags = card.get("tags")
    if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
        errors.append(f"{where}.tags: must be list of strings")
    for f in ("trend", "genre"):  # 신규 앱만 쓰는 선택 필드
        if f in card and not (isinstance(card[f], str) and not _MARKUP_RE.search(card[f])):
            errors.append(f"{where}.{f}: must be plain text string")
    if "backfill" in card and not isinstance(card["backfill"], bool):
        errors.append(f"{where}.backfill: must be boolean")
    if sec_id == "reading":
        _validate_reading(card, where, errors)


_READING_KINDS = ("basic", "fresh")


def _validate_reading(card: dict, where: str, errors: list) -> None:
    """오늘의 읽을거리 카드: kind, track, topic은 꼭, learn·topic_no·topic_total은 있으면 검사한다."""
    if card.get("kind") not in _READING_KINDS:
        errors.append(f"{where}.kind: must be one of {_READING_KINDS}")
    for f in ("track", "topic"):
        v = card.get(f)
        if not isinstance(v, str) or not v.strip() or _MARKUP_RE.search(v):
            errors.append(f"{where}.{f}: required plain text string")
    if "learn" in card and not (isinstance(card["learn"], str) and not _MARKUP_RE.search(card["learn"])):
        errors.append(f"{where}.learn: must be plain text string")
    for f in ("topic_no", "topic_total"):
        if f in card and not (isinstance(card[f], int) and not isinstance(card[f], bool) and card[f] > 0):
            errors.append(f"{where}.{f}: must be a positive integer")


def validate_feed(d: dict) -> list[str]:
    errors: list[str] = []
    if not isinstance(d, dict):
        return ["feed: must be an object"]
    date = d.get("date")
    if not isinstance(date, str) or not _DATE_RE.match(date):
        errors.append("date: must be YYYY-MM-DD")
    if not isinstance(d.get("generated_at"), str) or not d.get("generated_at"):
        errors.append("generated_at: required string")

    t = d.get("try_today")
    if t is not None:
        if not isinstance(t, dict):
            errors.append("try_today: must be null or object")
        else:
            for f in _TRY_FIELDS:
                if not isinstance(t.get(f), str) or not t[f].strip():
                    errors.append(f"try_today.{f}: required non-empty string")
            if "icon" in t and not (t["icon"] is None or isinstance(t["icon"], str)):
                errors.append("try_today.icon: must be string or null")

    sections = d.get("sections")
    if not isinstance(sections, list):
        errors.append("sections: must be a list")
        return errors

    ids = [s.get("id") if isinstance(s, dict) else None for s in sections]
    bad = False
    for i in ids:
        if i not in FEED_ORDER:
            errors.append(f"sections.id: unknown section id '{i}'")
            bad = True
    if len(set(ids)) != len(ids):
        errors.append("sections.id: duplicate section ids")
        bad = True
    if not bad:
        pos = [FEED_ORDER.index(i) for i in ids]
        if pos != sorted(pos):
            errors.append(f"sections: wrong order {ids}; expected relative order {FEED_ORDER}")

    seen: set = set()
    for si, s in enumerate(sections):
        if not isinstance(s, dict):
            errors.append(f"sections[{si}]: must be an object")
            continue
        sid = s.get("id")
        if not isinstance(s.get("title"), str) or not s.get("title"):
            errors.append(f"sections[{si}].title: required string")
        cards = s.get("cards")
        if not isinstance(cards, list):
            errors.append(f"sections[{si}].cards: must be a list")
            continue
        for ci, card in enumerate(cards):
            _validate_card(card, sid, f"sections[{si}].cards[{ci}]", seen, errors)
    return errors
