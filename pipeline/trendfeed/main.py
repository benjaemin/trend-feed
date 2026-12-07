"""파이프라인 실행: 수집 -> 선택 -> 요약 -> 이미지 -> 발행."""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from trendfeed.checks import load_glossary, run_checks
from trendfeed.collect import collect_all, pool_keep
from trendfeed.dedup import dedup
from trendfeed.history import History
from trendfeed.http import get_session
from trendfeed.images import enrich_items, fill_images
from trendfeed.models import SECTION_ORDER, SECTION_TITLES, DailyFeed, Item
from trendfeed.notify import build_message, send_telegram
from trendfeed.publish import rebuild_index, write_feed
from trendfeed.reading import pick_reading, settle_reading
from trendfeed.select import COUNTS, _end_of_day, drop_stale, select_sections, settle
from trendfeed.sources.apps import fetch_app_details, fetch_appstore_ranking, trending_apps
from trendfeed.summarize import GeminiClient, build_section, pick_try_today


def today_kst(now: datetime | None = None) -> date:
    now = now or datetime.now(timezone.utc)
    return (now.astimezone(timezone.utc) + timedelta(hours=9)).date()


def run(today: date, out_dir, state_path, dry_run: bool, session=None, client=None,
        report: dict | None = None) -> DailyFeed:
    """report를 주면 알림용 숫자(failed_sources, llm_sections, fallback_sections)를 채운다."""
    report = {} if report is None else report
    out_dir, state_path = Path(out_dir), Path(state_path)
    session = session or get_session()
    history = History.load(state_path)
    history.prune(today)
    history.forget_day(today)  # 같은 날 재실행이면 첫 실행과 같은 카드를 고른다
    # 출처·규칙이 바뀌기 전에 pool에 들어간 글(영어 글, 지금 필터에 안 맞는 글)은 보충에 쓰지 않는다
    history.pool = {cid: e for cid, e in history.pool.items() if pool_keep(Item.from_dict(e["item"]))}

    sources: list[dict] = []
    fresh = collect_all(session, report=sources)
    # 신규 앱: 앱스토어 한국 무료 순위 100 + 상세(lookup) 한 번
    errors: list[str] = []
    ranking = fetch_appstore_ranking(session, errors=errors)
    print(f"[collect] App Store: {'FAIL ' + errors[0] if errors else f'{len(ranking)} ranked'}", file=sys.stderr)
    detail_errors: list[str] = []
    details = fetch_app_details([i.extra["app_id"] for i in ranking], session, errors=detail_errors)
    if ranking:
        line = f"FAIL {detail_errors[0]}" if detail_errors else f"{len(details)} details"
        print(f"[collect] App Store 상세: {line}", file=sys.stderr)
    apps = trending_apps(ranking, history.appstore_baseline(today), details, today)
    if ranking:  # 가져오기에 실패했을 때 기준선을 지우지 않는다
        history.set_appstore(today, [i.extra["app_id"] for i in ranking])
    report["failed_sources"] = ([s["name"] for s in sources if s["error"]] + (["App Store"] if errors else [])
                                + (["App Store 상세"] if detail_errors else []))

    fresh = {sec: dedup(drop_stale(items, _end_of_day(today))) for sec, items in fresh.items()}
    fresh["new_apps"] = apps  # 앱 id로 이미 하나씩이라 중복 묶기를 거치지 않는다(순서도 그대로)
    print("[dedup] " + ", ".join(f"{sec} {len(items)}" for sec, items in fresh.items()), file=sys.stderr)

    if dry_run:
        client = None
    elif client is None:
        client = GeminiClient.from_env()
    # 신선도 점수는 실제 지금 기준(06:00 KST 실행). 지난 날짜를 다시 만들 때는 그날 끝 기준.
    now = datetime.now(timezone.utc) if today == today_kst() else None
    # 키가 있으면 LLM이 거를 몫까지 더 뽑고, 같은 요약 호출로 거른 뒤 개수에 맞춰 자른다
    selected = select_sections(fresh, history, today, now=now, over=client is not None)
    # 오늘의 읽을거리: 규칙으로만 고른다(LLM에 보내지 않음). 다른 섹션 후보로 뽑힌 글은 쓰지 않는다.
    reading = pick_reading(fresh, selected, history, today)
    enrich_items([it for sec in SECTION_ORDER for it in selected.get(sec, [])], session)
    results = {sec: build_section(sec, selected[sec], client, COUNTS[sec][1])
               for sec in SECTION_ORDER if selected.get(sec)}
    report["llm_sections"] = len(results) if client is not None else 0
    report["fallback_sections"] = sum(r.fell_back for r in results.values())
    cards_by_section = {sec: r.cards for sec, r in results.items() if r.cards}
    all_cards = [c for sec in SECTION_ORDER for c in cards_by_section.get(sec, [])]
    try_today = pick_try_today(all_cards, client)
    fill_images(all_cards, session)

    feed = DailyFeed(
        date=today.isoformat(),
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        try_today=try_today,
        sections=([{"id": "reading", "title": SECTION_TITLES["reading"], "cards": reading.cards}]
                  if reading.cards else [])
        + [{"id": sec, "title": SECTION_TITLES[sec], "cards": cards_by_section[sec]}
           for sec in SECTION_ORDER if cards_by_section.get(sec)],
    )
    write_feed(feed, out_dir)
    rebuild_index(out_dir)
    settle(history, {sec: (r.used, [it for it, _ in r.rejected], r.leftover) for sec, r in results.items()}, today)
    settle_reading(history, reading, today)
    # 점검: 기초 재고, 출처 연속 실패, 새 용어 후보(규칙만). 알릴 것이 있을 때만 텔레그램에 붙는다.
    health = sources + [{"name": "App Store", "error": errors[0] if errors else None}]
    if ranking:
        health.append({"name": "App Store 상세", "error": detail_errors[0] if detail_errors else None})
    report["checks"] = run_checks(history, fresh, health, today, basics=reading.basics, glossary=load_glossary())
    history.save(state_path)
    return feed


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="trendfeed.main")
    ap.add_argument("--dry-run", action="store_true", help="Gemini 호출 없이 대체 요약만 쓴다")
    ap.add_argument("--date", help="YYYY-MM-DD (기본: 오늘 KST)")
    ap.add_argument("--out", default="../web/public/data")
    ap.add_argument("--state", default="../state/history.json")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    today = date.fromisoformat(a.date) if a.date else today_kst()
    report: dict = {}
    try:
        feed = run(today, Path(a.out).resolve(), Path(a.state).resolve(), a.dry_run, report=report)
    except Exception as e:
        if not a.dry_run:
            send_telegram(f"트렌드피드 생성 실패: {type(e).__name__}")
        raise
    counts = ", ".join(f"{s['id']} {len(s['cards'])}" for s in feed.sections) or "섹션 없음"
    failed = report.get("failed_sources") or []
    fb, llm = report.get("fallback_sections", 0), report.get("llm_sections", 0)
    print(f"{feed.date}: {counts} / try_today {'있음' if feed.try_today else '없음'}"
          f" / 요약 대체 {fb}/{llm} 섹션 / 출처 실패 {len(failed)}" + (f" ({', '.join(failed)})" if failed else ""))
    for c in report.get("checks") or []:
        print(f"[점검] {c}")
    if not a.dry_run:
        send_telegram(build_message(feed, os.environ.get("PAGE_URL", ""), fallback=(fb, llm),
                                    failed_sources=len(failed), checks=report.get("checks")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
