"""피드 JSON 저장과 보관함 색인."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from trendfeed.models import DailyFeed, clean_text
from trendfeed.schema import _validate_card, validate_feed

_DATE_FILE = re.compile(r"^\d{4}-\d{2}-\d{2}\.json$")
_TEXT_FIELDS = ("summary", "why", "changed", "tech", "domain", "one_liner", "why_hot",
                "company", "problem", "result", "lead", "points", "learn", "topic")


def _dump(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def _drop_invalid_cards(d: dict) -> None:
    """검증에 걸리는 카드만 뺀다(한 장 때문에 하루 피드를 잃지 않게). 뺀 카드는 stderr에 남긴다."""
    sections = d.get("sections")
    if not isinstance(sections, list):
        return
    seen: set = set()
    for s in sections:
        if not isinstance(s, dict) or not isinstance(s.get("cards"), list):
            continue
        keep = []
        for ci, card in enumerate(s["cards"]):
            errs: list[str] = []
            _validate_card(card, s.get("id"), f"{s.get('id')}[{ci}]", seen, errs)
            if errs:
                cid = card.get("id") if isinstance(card, dict) else "?"
                print(f"[publish] dropped card {cid}: {errs[0]}", file=sys.stderr)
                continue
            keep.append(card)
        s["cards"] = keep
    d["sections"] = [s for s in sections if not isinstance(s, dict) or s.get("cards") != []]
    t = d.get("try_today")
    ids = {c.get("id") for s in d["sections"] if isinstance(s, dict) for c in s.get("cards") or []}
    if t is None:
        return
    bad = validate_feed({"date": "2000-01-01", "generated_at": "x", "try_today": t, "sections": []})
    if bad or t.get("card_id") not in ids:
        print(f"[publish] dropped try_today: {bad[0] if bad else 'its card is gone'}", file=sys.stderr)
        d["try_today"] = None


def write_feed(feed: DailyFeed, out_dir) -> Path:
    d = feed.to_dict()
    had_cards = any(s["cards"] for s in d.get("sections") or [])
    _drop_invalid_cards(d)
    if had_cards and not any(s.get("cards") for s in d["sections"] if isinstance(s, dict)):
        raise ValueError("invalid feed: every card failed validation")
    errors = validate_feed(d)
    if errors:
        raise ValueError("invalid feed: " + "; ".join(errors[:5]))
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    p = out / f"{feed.date}.json"
    _dump(p, d)
    return p


def _card_text(card: dict) -> str:
    parts: list[str] = []
    for k in _TEXT_FIELDS:
        v = card.get(k)
        if isinstance(v, list):
            parts.extend(str(x) for x in v)
        elif isinstance(v, str):
            parts.append(v)
    return clean_text(" ".join(parts))


def rebuild_index(out_dir) -> None:
    out = Path(out_dir)
    files = sorted((p for p in out.glob("*.json") if _DATE_FILE.match(p.name)),
                   key=lambda p: p.stem, reverse=True)
    dates: list[str] = []
    entries: list[dict] = []
    for p in files:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            date = d["date"]
            for s in d["sections"]:
                for c in s["cards"]:
                    entries.append({"id": c["id"], "date": date, "section": s["id"],
                                    "title": c["title"], "source": c["source"],
                                    "tags": list(c.get("tags") or []), "text": _card_text(c)})
        except Exception:  # noqa: BLE001  손상된 파일은 건너뛴다
            continue
        dates.append(date)
    _dump(out / "index.json", entries)
    _dump(out / "dates.json", dates)
