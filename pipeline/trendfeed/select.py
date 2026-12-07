"""섹션별 선택: 점수순, 출처 제한, pool 보충."""
from __future__ import annotations

import math
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone

from trendfeed.classify import has_hangul, is_question
from trendfeed.history import POOL_DAYS, History, app_key, pool_age_date, to_utc
from trendfeed.models import SECTION_ORDER, Item, card_id
from trendfeed.sources.apps import LABEL_NEW_RELEASE

# (lo, hi): hi가 하루 최대 개수다. lo는 계획상 최소 개수로 기록만 하고 선택에는 쓰지 않는다(모자라면 있는 만큼).
COUNTS = {"ai": (6, 8), "app_update": (3, 5), "new_apps": (1, 7), "adoption": (1, 2), "pm": (2, 3)}
MAX_PER_SOURCE = 2
QUESTION_PENALTY = 1.0  # 임시값
# LLM이 거를 몫까지 1.5배 뽑는다(임시값). 호출 수는 그대로다.
CANDIDATES = {sec: math.ceil(hi * 1.5) for sec, (_, hi) in COUNTS.items()}
# 신규 앱은 출처가 앱스토어 하나뿐이라 출처 제한을 풀어 둔다
SOURCE_CAP_OVERRIDE = {"new_apps": CANDIDATES["new_apps"]}
# 신규 앱은 점수가 아니라 trending_apps가 정한 순서(extra["order"])를 따른다.
# "순위 새로 진입"·"N계단 상승"은 그날 순위에서만 맞으므로 pool에 넣지도, 꺼내 쓰지도 않는다.
TREND_ORDERED = {"new_apps"}
# 신규 앱 7칸의 몫: "새로 나온 앱" 최대 4 + "순위 새로 진입"·"N계단 상승" 최대 3(임시값).
# 한쪽이 모자라면 다른 쪽으로 채운다.
NEW_RELEASE_QUOTA = 4


def trend_quota(ranked: list[Item], hi: int, limit: int) -> list[Item]:
    """신규 앱 후보(order 순)를 몫대로 고른다. 앞 hi개 = 새로 나온 앱 묶음 + 순위 진입·상승 묶음.
    묶음 안은 trending_apps 순서(새로 나온 앱은 최근 출시순, 진입은 순위순, 상승은 많이 오른 순).
    limit > hi(LLM이 거를 몫까지 더 뽑을 때)면 남는 후보를 같은 순서로 뒤에 붙인다."""
    new = [i for i in ranked if i.extra.get("trend") == LABEL_NEW_RELEASE]
    movers = [i for i in ranked if i.extra.get("trend") != LABEL_NEW_RELEASE]
    n_new = min(len(new), NEW_RELEASE_QUOTA)
    n_mov = min(len(movers), hi - n_new)
    n_new = min(len(new), hi - n_mov)
    head = new[:n_new] + movers[:n_mov]
    return (head + new[n_new:] + movers[n_mov:])[:limit]


def _end_of_day(today: date) -> datetime:
    return datetime(today.year, today.month, today.day, 23, 59, 59, tzinfo=timezone.utc)


POOL_SUMMARY_MAX = 300  # pool은 매일 커밋되니 요약을 줄여 저장한다(M6)


def pool_dict(it: Item) -> dict:
    d = it.to_dict()
    d["summary"] = (d.get("summary") or "")[:POOL_SUMMARY_MAX]
    d["extra"].pop("blocks", None)  # 원문 본문은 그날 카드에만 쓰고 저장하지 않는다
    return d


def drop_stale(items: list[Item], now: datetime) -> list[Item]:
    """발행 14일이 지난 글을 뺀다. 날짜 없는 글은 남긴다. 중복 제거 전에 불러 흔한 단어 계산을 가볍게 한다."""
    cutoff = to_utc(now) - timedelta(days=POOL_DAYS)
    return [i for i in items if (to_utc(i.published) is None or to_utc(i.published) >= cutoff)]


def score(item: Item, now: datetime) -> float:
    s = 2.0 * int(item.extra.get("coverage") or 1)
    pub = to_utc(item.published)
    if pub is not None:
        age = now - pub
        if age <= timedelta(hours=24):
            s += 1
        elif age <= timedelta(hours=72):
            s += 0.5
    if is_question(item.title):  # 질문형 제목은 뒤로(LLM 없이는 사실형으로 못 고친다)
        s -= QUESTION_PENALTY
    return s


def _recency(item: Item) -> float:
    pub = to_utc(item.published)
    return pub.timestamp() if pub else float("-inf")


def _rank(items: list[Item], now: datetime) -> list[Item]:
    """점수순. 보충 출처(extra["supplement"], 구글 뉴스 검색)는 점수와 상관없이 일반 출처 뒤에 둔다."""
    return sorted(items, key=lambda i: (not i.extra.get("supplement"), score(i, now), _recency(i)), reverse=True)


def _pick(ranked: list[Item], chosen: list[Item], limit: int, cap: int = MAX_PER_SOURCE) -> None:
    per_source: dict[str, int] = {}
    for c in chosen:
        per_source[c.source] = per_source.get(c.source, 0) + 1
    for it in ranked:
        if len(chosen) >= limit:
            break
        if per_source.get(it.source, 0) >= cap:
            continue
        chosen.append(it)
        per_source[it.source] = per_source.get(it.source, 0) + 1


def select_sections(fresh: dict[str, list[Item]], history: History, today: date,
                    now: datetime | None = None, over: bool = False) -> dict[str, list[Item]]:
    """섹션마다 점수순으로 고른다. over=True면 LLM이 거를 몫까지 CANDIDATES개를 고른다."""
    now = to_utc(now) if now else _end_of_day(today)
    cutoff = now - timedelta(days=POOL_DAYS)
    result: dict[str, list[Item]] = {}
    taken: set[str] = set()  # 앞 섹션에서 고른 글(같은 글이 두 섹션에 나오면 발행 단계에서 빠져 한 장 모자랐다)
    for section in SECTION_ORDER:
        hi = COUNTS[section][1]
        if over:
            hi = CANDIDATES[section]
        blocked = lambda it: (card_id(it.url) in history.shown or card_id(it.url) in taken
                              or (section == "new_apps" and app_key(it) in history.apps))
        cands = []
        for it in fresh.get(section, []):
            pub = to_utc(it.published)
            if pub is not None and pub < cutoff:
                continue
            if blocked(it):
                continue
            cands.append(it)
        trend = section in TREND_ORDERED
        if trend:
            ranked = sorted(cands, key=lambda i: i.extra.get("order", math.inf))
            ranked = trend_quota(ranked, COUNTS[section][1], hi)
        else:
            ranked = _rank(cands, now)
        chosen: list[Item] = []
        cap = SOURCE_CAP_OVERRIDE.get(section, MAX_PER_SOURCE)
        _pick(ranked, chosen, hi, cap)
        if trend:
            if chosen:
                result[section] = chosen
                taken.update(card_id(c.url) for c in chosen)
            continue
        chosen_ids = {card_id(c.url) for c in chosen}
        # 선택 못 한 신선한 글은 pool로
        for it in ranked:
            cid = card_id(it.url)
            if cid in chosen_ids:
                continue
            if cid not in history.pool:
                history.pool[cid] = {"item": pool_dict(it), "first_seen": today.isoformat()}
        # 모자라면 pool에서 보충
        if len(chosen) < hi:
            pool_items = []
            for cid, entry in history.pool.items():
                if cid in chosen_ids or pool_age_date(entry) < cutoff.date():
                    continue
                it = Item.from_dict(entry["item"])
                pub = to_utc(it.published)
                if pub is not None and pub < cutoff:  # 발행일도 14일 안이어야 한다
                    continue
                if it.section != section or blocked(it):
                    continue
                if not has_hangul(it.title):  # 한국어 출처로 바꾸기 전 pool에 남은 영어 글
                    continue
                pool_items.append(it)
            n_fresh = len(chosen)
            _pick(_rank(pool_items, now), chosen, hi, cap)  # 출처 제한은 신선한 글과 함께 센다
            for i in range(n_fresh, len(chosen)):
                chosen[i] = replace(chosen[i], extra={**chosen[i].extra, "backfill": True})
        # 고른 글을 pool에서 지우지 않는다. 본 글 기록이 다시 고르는 것을 막고,
        # 같은 날 재실행(forget_day)에서는 같은 보충 글을 다시 고를 수 있다.
        if chosen:
            result[section] = chosen
            taken.update(card_id(c.url) for c in chosen)
    return result


def mark_shown(history: History, selected: dict[str, list[Item]], today: date) -> None:
    for section, items in selected.items():
        for it in items:
            cid = card_id(it.url)
            history.shown[cid] = today.isoformat()
            if section == "new_apps":
                history.apps[app_key(it)] = today.isoformat()


def settle(history: History, outcome: dict[str, tuple[list[Item], list[Item], list[Item]]], today: date) -> None:
    """섹션별 (쓴 글, 거른 글, 남은 글)을 기록한다.
    쓴 글과 거른 글은 본 글로 남겨 다시 고르지 않고, 남은 글은 pool로 돌려 내일 후보로 쓴다."""
    used = {sec: u for sec, (u, _, _) in outcome.items()}
    mark_shown(history, used, today)
    for sec, (_, rejected, leftover) in outcome.items():
        for it in rejected:
            history.shown[card_id(it.url)] = today.isoformat()
        if sec in TREND_ORDERED:
            continue
        for it in leftover:
            cid = card_id(it.url)
            if cid in history.shown or cid in history.pool:
                continue
            extra = {k: v for k, v in it.extra.items() if k != "backfill"}
            history.pool[cid] = {"item": pool_dict(replace(it, extra=extra)), "first_seen": today.isoformat()}
