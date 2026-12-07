"""트렌드피드 공통 데이터 모델."""
from __future__ import annotations

import hashlib
import html
import re
from dataclasses import dataclass, field, asdict
from datetime import datetime

# 수집·선택·요약을 거치는 섹션(LLM에 보내는 것도 이것뿐이다)
SECTION_ORDER = ["ai", "app_update", "new_apps", "adoption", "pm"]
# 피드 JSON의 섹션 순서. reading(오늘의 읽을거리)은 '오늘 써볼 것' 바로 다음, 수집 섹션보다 앞이다.
# reading은 규칙으로만 만들고(trendfeed.reading) LLM에 보내지 않는다.
FEED_ORDER = ["reading", *SECTION_ORDER]
SECTION_TITLES = {
    "reading": "오늘의 읽을거리",
    "ai": "AI 트렌드",
    "app_update": "앱 새 기능",
    "new_apps": "요즘 뜨는 신규 앱",
    "adoption": "국내 AI 도입 사례",
    "pm": "PM 실무",
}

# 실제 HTML 태그만 지운다. <think>처럼 글로 쓴 꺾쇠는 남겼다가 ‹›로 바꾼다.
_HTML_TAGS = (
    "a|abbr|article|aside|audio|b|blockquote|body|br|button|canvas|caption|center|cite|code|col|colgroup|dd|del|"
    "div|dl|dt|em|embed|figcaption|figure|font|footer|form|h[1-6]|head|header|hr|html|i|iframe|img|input|ins|"
    "label|li|link|main|mark|meta|nav|noscript|object|ol|p|param|path|picture|pre|q|s|script|section|small|"
    "source|span|strong|style|sub|sup|svg|table|tbody|td|th|thead|time|title|tr|track|u|ul|video|wbr"
)
_TAG_RE = re.compile(r"</?(?:" + _HTML_TAGS + r")(?:\s[^<>]*)?/?>|<!--.*?-->", re.I | re.S)
_ANGLE_RE = re.compile(r"<([^<>]*)>")
_ENTITY_RE = re.compile(r"&(?=#\d+;|#x[0-9a-fA-F]+;|[A-Za-z]+;)")
_WS_RE = re.compile(r"\s+")


def card_id(url: str) -> str:
    return hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]


def clean_text(s: str) -> str:
    """HTML 태그와 엔티티를 제거하고 공백을 정리한다."""
    if not s:
        return ""
    # 두 번 이스케이프된 피드(&amp;amp;, &lt;p&gt;)도 있어 더 바뀌지 않을 때까지 되풀이한다
    for _ in range(8):
        nxt = html.unescape(_TAG_RE.sub(" ", s))
        if nxt == s:
            break
        s = nxt
    s = _ANGLE_RE.sub(lambda m: f"‹{m.group(1)}›", s)  # 남은 꺾쇠는 글자로(검증에 걸리지 않게)
    s = _ENTITY_RE.sub("＆", s)
    return _WS_RE.sub(" ", s).strip()


@dataclass
class Item:
    """수집기가 내놓는 원본 글."""
    section: str
    source: str
    title: str
    url: str
    published: datetime | None
    summary: str = ""
    extra: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "section": self.section,
            "source": self.source,
            "title": self.title,
            "url": self.url,
            "published": self.published.isoformat() if self.published else None,
            "summary": self.summary,
            "extra": dict(self.extra),
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Item":
        pub = d.get("published")
        return cls(
            section=d["section"],
            source=d["source"],
            title=d["title"],
            url=d["url"],
            published=datetime.fromisoformat(pub) if pub else None,
            summary=d.get("summary", ""),
            extra=dict(d.get("extra") or {}),
        )


@dataclass
class Card:
    id: str
    section: str
    title: str
    url: str
    source: str
    published: str | None = None
    image: str | None = None
    tags: list[str] = field(default_factory=list)
    # ai, app_update
    summary: list[str] | None = None
    why: str | None = None
    terms: list[dict] | None = None
    # app_update
    changed: str | None = None
    tech: str | None = None
    domain: str | None = None
    # new_apps
    rank: int | None = None
    icon: str | None = None
    one_liner: str | None = None
    why_hot: str | None = None
    trend: str | None = None   # 왜 골랐는지("새로 나온 앱", "순위 새로 진입", "N계단 상승")
    genre: str | None = None   # 앱스토어 장르(한국어)
    # adoption
    company: str | None = None
    problem: str | None = None
    result: str | None = None
    lead: str | None = None
    # pm
    author: str | None = None
    org: str | None = None
    points: list[str] | None = None
    # reading: kind "basic"(기초 목록) | "fresh"(그날 새 설명형 글). topic_no/topic_total은 분야 안 주제 순번/주제 수
    kind: str | None = None
    track: str | None = None
    topic: str | None = None
    topic_no: int | None = None
    topic_total: int | None = None
    learn: str | None = None
    # 14일 보충 글이면 True. True일 때만 직렬화한다.
    backfill: bool = False

    def to_dict(self) -> dict:
        d = asdict(self)
        if not d.pop("backfill"):
            return {k: v for k, v in d.items() if v is not None or k in _REQUIRED_NULLABLE}
        d["backfill"] = True
        return {k: v for k, v in d.items() if v is not None or k in _REQUIRED_NULLABLE}


# 값이 None이어도 항상 내보내는 필드
_REQUIRED_NULLABLE = {"published", "image"}


@dataclass
class DailyFeed:
    date: str
    generated_at: str
    try_today: dict | None
    sections: list[dict]  # {"id", "title", "cards": [Card|dict]}

    def to_dict(self) -> dict:
        secs = []
        for s in self.sections:
            cards = [c.to_dict() if isinstance(c, Card) else c for c in s["cards"]]
            secs.append({"id": s["id"], "title": s["title"], "cards": cards})
        return {
            "date": self.date,
            "generated_at": self.generated_at,
            "try_today": self.try_today,
            "sections": secs,
        }
