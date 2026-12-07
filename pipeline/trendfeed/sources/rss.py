from __future__ import annotations

from datetime import timedelta, timezone
from urllib.parse import urlparse

import feedparser
from dateutil import parser as dateparser

from trendfeed.http import HTTP_TIMEOUT, describe_error, get_session
from trendfeed.models import Item, clean_text

SUMMARY_MAX = 600
# config의 "tz" 이름 -> 고정 오프셋(서머타임이 없는 곳만)
TIMEZONES = {"Asia/Seoul": timezone(timedelta(hours=9), "KST")}
# 구글 뉴스 검색에 섞여 오는 해외 기계번역 매체(2026-12-07 결과에서 모음)
GOOGLE_NEWS_SKIP_OUTLETS = {"Vietnam.vn", "Dosya Haber", "Investing.com 한국어", "IDNFinancials", "remio",
                            "Unite.AI", "RouteNote", "آي-فون إسلام", "Martin Cid Magazine", "TIKR.com"}


def _parse_date(e, tz: str | None = None):
    """tz를 주면 시간대 없는 날짜를 그 시간대로 본다(없으면 naive 그대로, 나중에 UTC로 본다)."""
    for key in ("published", "updated"):
        if e.get(key):
            try:
                dt = dateparser.parse(e[key])
            except (ValueError, TypeError, OverflowError):
                continue
            if dt is not None and dt.tzinfo is None and tz in TIMEZONES:
                dt = dt.replace(tzinfo=TIMEZONES[tz])
            return dt
    return None


def _image(e):
    for key in ("media_content", "media_thumbnail"):
        for m in e.get(key) or []:
            if m.get("url"):
                return m["url"]
    for enc in e.get("enclosures") or []:
        if str(enc.get("type", "")).startswith("image") and enc.get("href"):
            return enc["href"]
    return None


def _categories(e) -> list[str]:
    return [t["term"].strip() for t in e.get("tags") or [] if isinstance(t.get("term"), str) and t["term"].strip()]


def _truncated(title: str) -> bool:
    """따옴표가 열리고 안 닫혔으면 잘린 제목으로 본다(구글 뉴스가 긴 제목을 자른다)."""
    return (title.count("“") > title.count("”") or title.count("‘") > title.count("’")
            or title.count('"') % 2 == 1)


def _outlet(e) -> str | None:
    """구글 뉴스 항목의 매체 이름(<source>). 이름 대신 주소가 오면 도메인을 쓴다."""
    src = e.get("source") or {}
    name = clean_text(src.get("title") or "")
    if name.startswith("http"):
        host = urlparse(name).hostname or ""
        name = host[4:] if host.startswith("www.") else host
    return name or None


def fetch_feed(url: str, section: str, name: str, session=None, errors: list | None = None,
               tz: str | None = None, google_news: bool = False) -> list[Item]:
    """실패하면 빈 목록. errors를 주면 실패 이유(예외 클래스·HTTP 상태)를 붙인다.
    google_news=True(구글 뉴스 검색 RSS): 제목 끝 " - 매체명"을 떼고 매체명을 출처로 쓴다.
    해외 기계번역 매체와 따옴표 안에서 잘린 제목은 뺀다. 설명은 제목+매체명뿐이라 버리고, 링크는 news.google.com 경유 주소 그대로 둔다(원문 주소 풀기는 불안정).
    extra["supplement"]로 표시해 선택에서 블로그 사례보다 뒤에 둔다."""
    try:
        session = session or get_session()
        resp = session.get(url, timeout=HTTP_TIMEOUT)
        resp.raise_for_status()
        parsed = feedparser.parse(resp.text)
        items: list[Item] = []
        for e in parsed.entries:
            link, title = e.get("link"), clean_text(e.get("title") or "")
            if not link or not title:
                continue
            extra = {"feed": url}
            img = _image(e)
            if img:
                extra["image"] = img
            cats = _categories(e)
            if cats:
                extra["categories"] = cats
            source = name
            summary = clean_text(e.get("summary") or e.get("description") or "")[:SUMMARY_MAX]
            if google_news:
                summary = ""
                extra.update({"supplement": True, "via": name})
                outlet = _outlet(e)
                if outlet in GOOGLE_NEWS_SKIP_OUTLETS:
                    continue
                raw = clean_text((e.get("source") or {}).get("title") or "")
                for suffix in (outlet, raw):
                    if suffix and title.endswith(f" - {suffix}"):
                        title = title[: -len(suffix) - 3].strip()
                        break
                if _truncated(title):
                    continue
                source = outlet or name
            items.append(Item(
                section=section, source=source, title=title, url=link,
                published=_parse_date(e, tz), summary=summary, extra=extra,
            ))
        return items
    except Exception as exc:  # noqa: BLE001 - 한 출처의 실패가 전체를 막지 않는다
        if errors is not None:
            errors.append(describe_error(exc))
        return []
