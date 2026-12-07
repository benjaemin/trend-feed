"""앱 출처: 앱스토어 한국 무료 순위 100과 앱 상세(lookup), 오늘의 신규 앱 고르기."""
from __future__ import annotations

import json
import re
from dataclasses import replace
from datetime import date, timedelta

from trendfeed.http import HTTP_TIMEOUT, describe_error, get_session
from trendfeed.models import Item, clean_text

APPSTORE_URL = "https://rss.marketingtools.apple.com/api/v2/kr/apps/top-free/100/apps.json"
LOOKUP_URL = "https://itunes.apple.com/lookup?country=kr&id={ids}"
NEW_RELEASE_DAYS = 365  # 첫 출시가 이 안이면 "새로 나온 앱"(임시값)
RISE_MIN = 10           # 어제보다 이만큼 오르면 "N계단 상승"(임시값)
APP_SUMMARY_MAX = 300
GAME_GENRES = {"게임", "Games"}  # PM 트렌드 공부용이라 게임은 뺀다

LABEL_NEW_RELEASE = "새로 나온 앱"
LABEL_NEW_ENTRY = "순위 새로 진입"
_BULLET_RE = re.compile(r"^[\s■□▶▷►●○◆◇•·※★☆✔✓\-–—*>]+")


def _date(s) -> date | None:
    if not isinstance(s, str) or len(s) < 10:
        return None
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        return None


def app_summary(text) -> str:
    """앱 설명을 줄 단위로 다듬는다(앞 글머리표·태그 제거, 빈 줄 제거). 첫 줄이 보통 소개 문장이다."""
    lines = []
    for line in (text or "").replace("\r", "\n").split("\n"):
        line = clean_text(_BULLET_RE.sub("", line))
        if line:
            lines.append(line)
    return "\n".join(lines)[:APP_SUMMARY_MAX].rstrip()


def _get_with_retry(session, url: str, tries: int):
    for attempt in range(tries):
        try:
            resp = session.get(url, timeout=HTTP_TIMEOUT)
            resp.raise_for_status()
            return resp
        except Exception:  # noqa: BLE001
            if attempt == tries - 1:
                raise


RANKING_TRIES = 2  # 순위 API가 가끔 응답을 안 준다(2026-12-07 ReadTimeout 2번 중 1번)


def fetch_appstore_ranking(session=None, errors: list | None = None) -> list[Item]:
    try:
        session = session or get_session()
        resp = _get_with_retry(session, APPSTORE_URL, RANKING_TRIES)
        results = json.loads(resp.text)["feed"]["results"]
        items: list[Item] = []
        for rank, r in enumerate(results, start=1):
            if not r.get("id") or not r.get("name") or not r.get("url"):
                continue
            extra = {"app_id": str(r["id"]), "icon": r.get("artworkUrl100"), "rank": rank}
            genres = r.get("genres") or []
            if genres and genres[0].get("name"):
                extra["genre"] = genres[0]["name"]
            if _date(r.get("releaseDate")):
                extra["released"] = _date(r["releaseDate"]).isoformat()
            items.append(Item(
                section="new_apps", source="App Store", title=clean_text(r["name"]),
                url=r["url"], published=None, summary="", extra=extra,
            ))
        return items
    except Exception as exc:  # noqa: BLE001
        if errors is not None:
            errors.append(describe_error(exc))
        return []


def lookup_url(ids: list[str]) -> str:
    return LOOKUP_URL.format(ids=",".join(ids))


def fetch_app_details(ids: list[str], session=None, errors: list | None = None) -> dict[str, dict]:
    """앱 상세를 한 번에 받는다. {app_id: {released, genre, game, summary, icon}}. 실패하면 빈 dict."""
    if not ids:
        return {}
    try:
        session = session or get_session()
        resp = session.get(lookup_url(ids), timeout=HTTP_TIMEOUT)
        resp.raise_for_status()
        out: dict[str, dict] = {}
        for r in json.loads(resp.text).get("results") or []:
            if not r.get("trackId"):
                continue
            genres = [g for g in (r.get("genres") or []) if isinstance(g, str) and g]
            primary = r.get("primaryGenreName")
            out[str(r["trackId"])] = {
                "released": _date(r.get("releaseDate")),
                "genre": genres[0] if genres else None,
                "game": primary in GAME_GENRES or bool(genres and genres[0] in GAME_GENRES),
                "summary": app_summary(r.get("description")),
                "icon": r.get("artworkUrl512") or r.get("artworkUrl100") or None,
            }
        return out
    except Exception as exc:  # noqa: BLE001
        if errors is not None:
            errors.append(describe_error(exc))
        return {}


def trending_apps(ranking: list[Item], prev_ids: list[str], details: dict[str, dict],
                  today: date) -> list[Item]:
    """오늘 순위에서 신규 앱 후보를 고르고 이유(trend)를 붙여 우선순위대로 돌려준다.
    1) 출시 365일 안: "새로 나온 앱"(최근 출시 먼저)
    2) 어제 순위에 없음: "순위 새로 진입"(지금 순위 순). 어제 목록 길이 안의 순위만 본다.
    3) 어제보다 10계단 이상: "N계단 상승"(많이 오른 순)
    게임과 나머지 앱은 뺀다. 기준선이 없는 첫 실행에는 1)만 나온다."""
    prev_rank = {aid: i for i, aid in enumerate(prev_ids, start=1)}
    picked: list[tuple[tuple, Item]] = []
    for it in ranking:
        aid = it.extra.get("app_id")
        cur = it.extra.get("rank")
        if not aid or not isinstance(cur, int):
            continue
        d = details.get(aid) or {}
        genre = d.get("genre") or it.extra.get("genre")
        if d.get("game") or genre in GAME_GENRES:
            continue
        released = d.get("released") or _date(it.extra.get("released"))
        if released and today - released <= timedelta(days=NEW_RELEASE_DAYS):
            label, key = LABEL_NEW_RELEASE, (0, -released.toordinal(), cur)
        elif prev_ids and aid not in prev_rank and cur <= len(prev_ids):
            label, key = LABEL_NEW_ENTRY, (1, cur)
        elif aid in prev_rank and prev_rank[aid] - cur >= RISE_MIN:
            rise = prev_rank[aid] - cur
            label, key = f"{rise}계단 상승", (2, -rise, cur)
        else:
            continue
        extra = {**it.extra, "icon": d.get("icon") or it.extra.get("icon"), "trend": label}
        if genre:
            extra["genre"] = genre
        # 출시일은 published로 쓰지 않는다(14일 지난 글 거르기에 걸린다)
        picked.append((key, replace(it, summary=d.get("summary") or it.summary, extra=extra)))
    picked.sort(key=lambda x: x[0])
    out = []
    for order, (_, it) in enumerate(picked):
        it.extra["order"] = order
        out.append(it)
    return out
