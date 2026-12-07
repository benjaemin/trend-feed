"""원문 HTML의 og:image / twitter:image로 카드 이미지를 채운다.
enrich_items는 고른 글의 원문을 한 번 받아 본문 블록(extra["blocks"])을 남긴다. 키 없는 요약의 재료다.
요약이 빈 글은 같은 요청에서 og:description을 읽어 요약 재료로 쓴다(I4)."""
from __future__ import annotations

import html
import re
import sys
from urllib.parse import urljoin, urlparse

from trendfeed.extract import extract_blocks
from trendfeed.http import get_session
from trendfeed.models import clean_text

IMAGE_TIMEOUT = 5
ARTICLE_TIMEOUT = 8      # 본문까지 받으니 이미지보다 조금 길게(임시값)
MAX_BYTES = 1024 * 1024  # 기사 페이지가 70~330KB라 본문이 잘리지 않게(임시값)
MAX_FETCHES = 40
_META_RE = re.compile(r"<meta\s[^>]*>", re.I)
_ATTR_RE = re.compile(r"""([a-zA-Z:_-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
_KEYS = {"og:image", "twitter:image"}
_DESC_KEYS = ("og:description", "twitter:description", "description")
DESC_MAX = 600
# 원문이 아니라 경유 페이지라 og:image·설명이 그 사이트 것(구글 뉴스 로고)인 곳
SKIP_HOSTS = ("news.google.com",)
# 앱스토어 설명은 이미 API로 받았다
NO_BODY_SECTIONS = ("new_apps",)


def _skip(url: str) -> bool:
    host = (urlparse(url or "").hostname or "").lower()
    return any(host == h or host.endswith("." + h) for h in SKIP_HOSTS)


def _read_html(resp) -> str:
    if hasattr(resp, "iter_content"):
        buf = b""
        for chunk in resp.iter_content(chunk_size=16384):
            buf += chunk
            if len(buf) >= MAX_BYTES:
                break
        if hasattr(resp, "close"):
            resp.close()
        return buf[:MAX_BYTES].decode("utf-8", errors="ignore")
    return (resp.text or "")[:MAX_BYTES]


def _metas(page: str):
    for tag in _META_RE.findall(page):
        attrs = {m.group(1).lower(): html.unescape(m.group(2) if m.group(2) is not None else m.group(3))
                 for m in _ATTR_RE.finditer(tag)}
        key = (attrs.get("property") or attrs.get("name") or "").lower()
        yield key, (attrs.get("content") or "").strip()


def find_description(page: str) -> str:
    found = {k: v for k, v in _metas(page) if k in _DESC_KEYS and v}
    for k in _DESC_KEYS:
        if found.get(k):
            return clean_text(found[k])[:DESC_MAX]
    return ""


def enrich_items(items, session=None) -> int:
    """고른 글의 원문을 한 번씩 받아 본문 블록·이미지를 남기고, 요약이 빈 글은 og:description으로 채운다.
    본문이나 설명을 얻은 글 수를 돌려준다. 실패한 글은 그대로 둔다(피드 요약으로 대신한다)."""
    session = session or get_session()
    todo = [it for it in items if it.section not in NO_BODY_SECTIONS and not _skip(it.url)][:MAX_FETCHES]
    filled = 0
    for it in todo:
        try:
            resp = session.get(it.url, timeout=ARTICLE_TIMEOUT, stream=True)
            resp.raise_for_status()
            page = _read_html(resp)
        except Exception:  # noqa: BLE001
            continue
        got = False
        try:
            blocks = extract_blocks(page)
        except Exception:  # noqa: BLE001
            blocks = []
        if blocks:
            it.extra["blocks"] = blocks
            got = True
        if not (it.summary or "").strip():
            desc = find_description(page)
            if desc:
                it.summary = desc
                got = True
        img = find_image(page, it.url)
        if img and not it.extra.get("image"):
            it.extra["image"] = img
        filled += got
    if todo:
        print(f"[images] read {filled}/{len(todo)} article bodies", file=sys.stderr)
    return filled


def find_image(page: str, base_url: str) -> str | None:
    found = None
    for tag in _META_RE.findall(page):
        attrs = {m.group(1).lower(): html.unescape(m.group(2) if m.group(2) is not None else m.group(3))
                 for m in _ATTR_RE.finditer(tag)}
        key = (attrs.get("property") or attrs.get("name") or "").lower()
        content = (attrs.get("content") or "").strip()
        if key not in _KEYS or not content:
            continue
        url = urljoin(base_url, content)
        if urlparse(url).scheme not in ("http", "https"):
            continue
        if key == "og:image":
            return url
        found = found or url
    return found


def fill_images(cards, session=None) -> None:
    session = session or get_session()
    fetched = filled = 0
    for c in cards:
        if c.image or _skip(c.url):
            continue
        if fetched >= MAX_FETCHES:
            break
        fetched += 1
        try:
            resp = session.get(c.url, timeout=IMAGE_TIMEOUT, stream=True)
            resp.raise_for_status()
            c.image = find_image(_read_html(resp), c.url)
        except Exception:  # noqa: BLE001
            c.image = None
        filled += bool(c.image)
    if fetched:
        print(f"[images] filled {filled}/{fetched}", file=sys.stderr)
