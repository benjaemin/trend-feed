"""텔레그램 알림."""
from __future__ import annotations

import os
import sys

import requests


def send_telegram(text, token=None, chat_id=None, session=None) -> bool:
    token = token or os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = chat_id or os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        return False
    session = session or requests
    try:
        r = session.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text, "disable_web_page_preview": False},
            timeout=10,
        )
        r.raise_for_status()
        return True
    except Exception as e:  # 토큰이 메시지에 섞일 수 있어 클래스 이름만 낸다
        print(f"텔레그램 알림 실패: {type(e).__name__}", file=sys.stderr)
        return False


def _title(card) -> str:
    return card["title"] if isinstance(card, dict) else card.title


def _get(card, key):
    return card.get(key) if isinstance(card, dict) else getattr(card, key, None)


def build_message(feed, page_url, fallback: tuple[int, int] | None = None, failed_sources: int = 0,
                  checks: list[str] | None = None) -> str:
    """fallback=(대체된 섹션 수, LLM을 부른 섹션 수). 대체나 출처 실패가 있으면 둘째 줄에 적는다."""
    news = [s for s in feed.sections if s["id"] != "reading"]  # 읽을거리는 따로 한 줄로 적는다
    total = sum(len(s["cards"]) for s in news)
    section = next((s for s in news if s["id"] == "ai" and s["cards"]), None)
    if section is None:
        section = next((s for s in news if s["cards"]), None)
    head = f"오늘 피드 {total}개"
    if section:
        head += f" · {_title(section['cards'][0])}"
    reading = next((c for s in feed.sections if s["id"] == "reading" for c in s["cards"]
                    if _get(c, "kind") == "basic"), None)
    notes = []
    if fallback and fallback[0] > 0:
        notes.append(f"요약 대체 {fallback[0]}/{fallback[1]} 섹션")
    if failed_sources:
        notes.append(f"출처 실패 {failed_sources}")
    lines = [head] + ([f"오늘의 읽을거리 · {_title(reading)}"] if reading else []) + ([" · ".join(notes)] if notes else []) + ([page_url] if page_url else [])
    if checks:  # 점검(checks.py): 알릴 것이 있을 때만 맨 뒤에 묶음으로
        lines += ["", "점검"] + [f"· {c}" for c in checks]
    return "\n".join(lines)
