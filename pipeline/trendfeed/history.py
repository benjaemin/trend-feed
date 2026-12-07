"""본 글·앱 기록과 후보 보관(pool)."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from trendfeed.models import Item

POOL_DAYS = 14
KEEP_DAYS = 60
_SPLIT_RE = re.compile(r" - | — |:")
_KEEP_RE = re.compile(r"[^0-9a-z가-힣]")


def app_key(item: Item) -> str:
    app_id = item.extra.get("app_id")
    if app_id:
        return f"appstore:{app_id}"
    t = _SPLIT_RE.split((item.title or "").lower(), maxsplit=1)[0]
    key = _KEEP_RE.sub("", t)
    return key or "url:" + (item.url or "").strip().lower().rstrip("/")


def to_utc(dt: datetime | None) -> datetime | None:
    """aware UTC로 맞춘다. naive는 UTC로 본다."""
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _d(s: str) -> date:
    return date.fromisoformat(s)


def pool_age_date(entry: dict) -> date:
    """pool 항목의 기준일: max(발행일, first_seen). 발행일이 없으면 first_seen."""
    first = _d(entry["first_seen"])
    pub = entry["item"].get("published")
    if pub:
        pd = to_utc(datetime.fromisoformat(pub)).date()
        return max(pd, first)
    return first


@dataclass
class History:
    shown: dict[str, str] = field(default_factory=dict)
    apps: dict[str, str] = field(default_factory=dict)
    appstore_prev_ids: list[str] = field(default_factory=list)
    pool: dict[str, dict] = field(default_factory=dict)
    # appstore_prev_ids를 받은 날짜와 그날 비교에 쓴 기준선(같은 날 재실행용)
    appstore_prev_date: str | None = None
    appstore_base_ids: list[str] = field(default_factory=list)
    # 오늘의 읽을거리. 기초 글 id -> 보여 준 날짜(지우지 않는다: 목록을 한 번씩만 돈다).
    reading_shown: dict[str, str] = field(default_factory=dict)
    # 새 설명형 글 card_id -> {"date", "topic"}. 주제별로 몇 번 나왔는지 세는 데 쓴다.
    reading_fresh: dict[str, dict] = field(default_factory=dict)
    # 점검(checks.py): 출처별 연속 실패 {"streak", "date"}, 새 용어 후보 {낱말: {날짜: [card_id]}}, 알린 낱말 {낱말: 날짜}
    source_fail: dict[str, dict] = field(default_factory=dict)
    term_seen: dict[str, dict] = field(default_factory=dict)
    term_alerted: dict[str, str] = field(default_factory=dict)

    @classmethod
    def load(cls, path) -> "History":
        p = Path(path)
        if not p.exists():
            return cls()
        d = json.loads(p.read_text(encoding="utf-8"))
        return cls(
            shown=dict(d.get("shown") or {}),
            apps=dict(d.get("apps") or {}),
            appstore_prev_ids=list(d.get("appstore_prev_ids") or []),
            pool=dict(d.get("pool") or {}),
            appstore_prev_date=d.get("appstore_prev_date") or None,
            appstore_base_ids=list(d.get("appstore_base_ids") or []),
            reading_shown=dict(d.get("reading_shown") or {}),
            reading_fresh=dict(d.get("reading_fresh") or {}),
            source_fail=dict(d.get("source_fail") or {}),
            term_seen=dict(d.get("term_seen") or {}),
            term_alerted=dict(d.get("term_alerted") or {}),
        )

    def save(self, path) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "shown": self.shown,
            "apps": self.apps,
            "appstore_prev_ids": self.appstore_prev_ids,
            "pool": self.pool,
            "appstore_prev_date": self.appstore_prev_date,
            "appstore_base_ids": self.appstore_base_ids,
            "reading_shown": self.reading_shown,
            "reading_fresh": self.reading_fresh,
            "source_fail": self.source_fail,
            "term_seen": self.term_seen,
            "term_alerted": self.term_alerted,
        }
        # 매일 커밋되므로 들여쓰기 없이 쓴다(M6)
        p.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    def forget_day(self, today: date) -> None:
        """같은 날 다시 돌릴 때 첫 실행이 남긴 '오늘 본 글·앱'을 지운다. 그래야 같은 카드를 다시 고른다."""
        t = today.isoformat()
        self.shown = {k: v for k, v in self.shown.items() if v != t}
        self.apps = {k: v for k, v in self.apps.items() if v != t}
        # 기초 글(reading_shown)은 남긴다: 같은 날이면 같은 글을 다시 쓴다(reading.pick_basic)
        self.reading_fresh = {k: v for k, v in self.reading_fresh.items()
                              if not (isinstance(v, dict) and v.get("date") == t)}
        self.term_alerted = {k: v for k, v in self.term_alerted.items() if v != t}  # 재실행이면 다시 알린다

    def appstore_baseline(self, today: date) -> list[str]:
        """신규 진입 비교 기준. 오늘 이미 순위를 받았다면 그때 쓴 기준선을 다시 쓴다."""
        if self.appstore_prev_date == today.isoformat():
            return list(self.appstore_base_ids)
        return list(self.appstore_prev_ids)

    def set_appstore(self, today: date, ids: list[str]) -> None:
        self.appstore_base_ids = self.appstore_baseline(today)
        self.appstore_prev_ids = list(ids)
        self.appstore_prev_date = today.isoformat()

    def prune(self, today: date) -> None:
        pool_cut = today - timedelta(days=POOL_DAYS)
        keep_cut = today - timedelta(days=KEEP_DAYS)
        def pool_ok(v) -> bool:
            try:
                return pool_age_date(v) >= pool_cut
            except Exception:  # noqa: BLE001  손상된 항목은 버린다
                return False

        def date_ok(v) -> bool:
            try:
                return _d(v) >= keep_cut
            except Exception:  # noqa: BLE001
                return False

        self.pool = {k: v for k, v in self.pool.items() if pool_ok(v)}
        self.shown = {k: v for k, v in self.shown.items() if date_ok(v)}
        self.apps = {k: v for k, v in self.apps.items() if date_ok(v)}
