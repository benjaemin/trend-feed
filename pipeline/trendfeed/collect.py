from __future__ import annotations

import sys

from trendfeed import config
from trendfeed.classify import (
    has_hangul, is_adoption_news, is_ai_news, is_ai_topical, is_app_feature_news, is_app_news, is_off_topic_news,
    is_pm_topical,
    surfit_section,
)
from trendfeed.http import describe_error
from trendfeed.models import Item
from trendfeed.sources.rss import fetch_feed

# config.py의 "filter" 이름 -> 남길 글인지 판정
FILTERS = {
    "ai": lambda i: is_ai_topical(i.title) and not is_off_topic_news(i.title, i.summary),
    "ai_news": lambda i: is_ai_news(i.title, i.summary),
    "app": lambda i: is_app_news(i.title),
    "pm": lambda i: is_pm_topical(i.title),
    "surfit_ai": lambda i: surfit_section(i.title, i.extra.get("categories"), i.summary) == "ai",
    "surfit_pm": lambda i: surfit_section(i.title, i.extra.get("categories"), i.summary) == "pm",
    "adoption_news": lambda i: is_adoption_news(i.title),
    "app_news": lambda i: is_app_feature_news(i.title),
}


def collect_all(session=None, report: list | None = None) -> dict[str, list[Item]]:
    """RSS 출처를 모두 모은다. 신규 앱(앱스토어 순위)은 여기서 부르지 않는다(실행 단계에서 붙인다).
    출처마다 한 줄을 stderr에 남기고, report를 주면 {section, name, fetched, kept, error}를 붙인다.
    제목에 한글이 없는 글(영어 글)은 필터 전에 뺀다."""
    out: dict[str, list[Item]] = {}
    for section, sources in config.SOURCES.items():
        items: list[Item] = []
        for src in sources:
            errors: list[str] = []
            fetched = kept = 0
            try:
                got = fetch_feed(src["url"], section, src["name"], session=session, errors=errors,
                                 tz=src.get("tz"), google_news=bool(src.get("google_news")))
                fetched = len(got)
                got = [i for i in got if has_hangul(i.title)]
                keep = FILTERS.get(src.get("filter"))
                if keep:
                    got = [i for i in got if keep(i)]
                kept = len(got)
                items.extend(got)
            except Exception as e:  # noqa: BLE001
                errors.append(describe_error(e))
            error = errors[0] if errors else None
            line = f"FAIL {error}" if error else f"{fetched} items, kept {kept}"
            print(f"[collect] {src['name']}: {line}", file=sys.stderr)
            if report is not None:
                report.append({"section": section, "name": src["name"], "fetched": fetched,
                               "kept": kept, "error": error})
        out[section] = items
    return out


def pool_keep(item: Item) -> bool:
    """pool에 남은 글을 지금 설정으로 다시 본다. 한국어가 아니면 빼고, 지금 출처 목록에 있는 출처면 그 필터를 다시 건다.
    (구글 뉴스 글은 출처가 매체명이라 extra["via"]로 찾는다.) 지금 설정에 없는 한국어 출처 글은 그대로 둔다."""
    if not has_hangul(item.title):
        return False
    name = item.extra.get("via") or item.source
    for src in config.SOURCES.get(item.section, []):
        if src["name"] == name:
            keep = FILTERS.get(src.get("filter"))
            return keep(item) if keep else True
    return True
