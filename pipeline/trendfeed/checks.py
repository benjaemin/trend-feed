"""매일 실행에서 하는 무료 점검(규칙만, LLM 없음). 알릴 것이 있을 때만 텔레그램에 '점검' 묶음을 붙인다.

1. 기초 읽을거리 재고: 안 보여 준 기초 글이 14개(=14일치) 이하면 알린다. 0개면 소진.
2. 출처 상태: 출처별 연속 실패 일수(history.source_fail). 3일 이상 연속 실패면 알린다(수집은 지금처럼 건너뛴다).
3. 새 용어 후보: 그날 수집한 글(제목·요약)에서 영문 대문자 약어(2~12자, 예: A2A, GEO)와 따옴표·꺾쇠로 감싼
   짧은 한국어 신조어를 모은다(history.term_seen, 최근 7일). 7일 안에 서로 다른 글 2건 이상에 나왔고
   용어 사전(web/src/lib/glossary.json의 용어·다른 이름)에 없으면 후보다. 많이 나온 순 5개까지, 낱말마다 한 번만 알린다.
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path

from trendfeed.history import History
from trendfeed.models import Item, card_id

BASICS_LOW = 14
SOURCE_FAIL_DAYS = 3
TERM_WINDOW_DAYS = 7
TERM_MIN_ITEMS = 2
TERM_TOP = 5
_IDS_PER_DAY = 10
GLOSSARY_PATH = Path(__file__).resolve().parents[2] / "web" / "src" / "lib" / "glossary.json"

_ACRONYM_RE = re.compile(r"(?<![A-Za-z0-9])[A-Z][A-Z0-9]{1,11}(?![A-Za-z0-9])")
_QUOTED_RE = re.compile(r"[‘'\"“「『<《]([^‘’'\"“”「」『』<>《》]{2,12})[’'\"”」』>》]")
_HANGUL_RE = re.compile(r"[가-힣]")
# 흔한 약어·나라·회사·단위(새 용어가 아님). 임시값.
STOP = {
    "AI", "IT", "US", "USA", "UK", "EU", "UN", "KR", "JP", "CN", "TV", "PC", "PD", "OS", "QR", "VR", "AR",
    "CEO", "CTO", "CFO", "COO", "CPO", "VP", "HR", "PR", "IR", "IPO", "ESG", "ETF", "ISA", "KPI", "SNS", "FAQ",
    "KT", "SK", "LG", "LGU", "CJ", "GS", "NH", "KB", "IBK", "NC", "HD", "HPE", "AMD", "TSMC", "IBM", "MS", "AWS",
    "NSA", "FBI", "NASA", "NYT", "WSJ", "CNN", "BBC", "CES", "MWC", "KST", "UTC", "GMT", "YOY", "QOQ",
    "Q1", "Q2", "Q3", "Q4", "H1", "H2", "PM", "AM", "OK", "NO", "VS", "GN", "ID", "PDF", "URL", "HTML", "CSS",
    "JS", "API", "APP", "BTS", "GPT", "LLM", "SW", "HW", "DX", "AX", "UX", "UI", "MAU", "DAU", "B2B", "B2C",
    "SKT", "KTX", "SRT", "KAIST", "MIT", "NFT", "USB", "LTE", "NEW", "TOP", "BEST", "SHOW",
    "NAVER", "KAKAO", "SAMSUNG", "APPLE", "GOOGLE", "META", "TOSS", "LINE", "NVIDIA", "INTEL", "OPENAI",
}


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", (s or "").lower())


# ---------- 1. 기초 목록 재고 ----------

def basics_left(basics: list[dict], history: History) -> int:
    return sum(b["id"] not in history.reading_shown for b in basics)


def basics_alert(basics: list[dict], history: History) -> str | None:
    if not basics:
        return None
    left = basics_left(basics, history)
    if left == 0:
        return "기초 목록 소진, 새 글만 나가는 중"
    if left <= BASICS_LOW:
        return f"기초 읽을거리 {left}일치 남음"
    return None


# ---------- 2. 출처 상태 ----------

def update_source_health(history: History, sources: list[dict], today: date) -> None:
    """sources: [{"name", "error"}]. 같은 이름이 여러 번이면 하나라도 실패하면 그날 실패."""
    t = today.isoformat()
    failed: dict[str, bool] = {}
    for s in sources:
        name = s.get("name")
        if name:
            failed[name] = failed.get(name, False) or bool(s.get("error"))
    for name, bad in failed.items():
        prev = history.source_fail.get(name) or {}
        base = int(prev.get("streak") or 0)
        if prev.get("date") == t:  # 같은 날 재실행: 오늘 몫은 이미 셌다
            base -= 1
        if bad:
            history.source_fail[name] = {"streak": base + 1, "date": t}
        else:
            history.source_fail.pop(name, None)


def source_alerts(history: History) -> list[str]:
    bad = sorted((v["streak"], n) for n, v in history.source_fail.items()
                 if isinstance(v, dict) and int(v.get("streak") or 0) >= SOURCE_FAIL_DAYS)
    return [f"출처 실패 {k}일째: {n}" for k, n in sorted(bad, key=lambda x: (-x[0], x[1]))]


# ---------- 3. 새 용어 후보 ----------

def candidates(item: Item) -> set[str]:
    text = f"{item.title or ''} {(item.summary or '')[:500]}"
    out = {m for m in _ACRONYM_RE.findall(text) if m not in STOP}
    for q in _QUOTED_RE.findall(text):
        q = q.strip()
        # 숫자가 든 것은 제품 이름·버전('제미나이 4 네온')이라 뺀다
        if _HANGUL_RE.search(q) and q.count(" ") <= 2 and not re.search(r"[.,!?…·0-9]", q):
            out.add(q)
    return out


def load_glossary(path=None) -> list[dict] | None:
    p = Path(path or GLOSSARY_PATH)
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def update_term_candidates(history: History, fresh: dict[str, list[Item]], today: date) -> None:
    t = today.isoformat()
    cut = (today - timedelta(days=TERM_WINDOW_DAYS - 1)).isoformat()
    seen: dict[str, dict] = {}
    for term, days in history.term_seen.items():  # 오늘 것(재실행)과 7일 밖은 지운다
        keep = {d: ids for d, ids in (days or {}).items() if d != t and d >= cut}
        if keep:
            seen[term] = keep
    for sec, items in fresh.items():
        if sec == "new_apps":  # 앱 이름·순위 글은 용어가 아니다
            continue
        for it in items:
            cid = card_id(it.url)
            for c in candidates(it):
                ids = seen.setdefault(c, {}).setdefault(t, [])
                if cid not in ids and len(ids) < _IDS_PER_DAY:
                    ids.append(cid)
    history.term_seen = seen


def term_alerts(history: History, glossary: list[dict] | None, today: date) -> list[str]:
    if glossary is None:  # 사전을 못 읽으면 모든 낱말이 후보가 되므로 알리지 않는다
        return []
    known = {_norm(x) for e in glossary for x in [e.get("term", ""), *(e.get("aliases") or [])]}
    cut = (today - timedelta(days=TERM_WINDOW_DAYS - 1)).isoformat()
    counts = []
    for term, days in history.term_seen.items():
        if term in history.term_alerted or _norm(term) in known:
            continue
        n = len({i for d, ids in days.items() if d >= cut for i in ids})
        if n >= TERM_MIN_ITEMS:
            counts.append((-n, term))
    top = [term for _, term in sorted(counts)[:TERM_TOP]]
    for term in top:
        history.term_alerted[term] = today.isoformat()
    return [f"새 용어 후보: {', '.join(top)}"] if top else []


# ---------- 묶음 ----------

def run_checks(history: History, fresh: dict[str, list[Item]], sources: list[dict], today: date,
               basics: list[dict] | None = None, glossary: list[dict] | None = None) -> list[str]:
    update_source_health(history, sources, today)
    update_term_candidates(history, fresh, today)
    lines = []
    b = basics_alert(basics or [], history)
    if b:
        lines.append(b)
    lines += source_alerts(history)
    lines += term_alerts(history, glossary, today)
    return lines
