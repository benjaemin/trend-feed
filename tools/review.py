"""TASKS.md + docs/results/T*.md + docs/REVIEW.md 를 읽어 검토 화면 review.html 을 만든다.

원본은 마크다운(에이전트가 읽고 고치기 쉬움), 화면은 HTML(사람이 보기 쉬움).
사용: python tools/review.py
"""
from __future__ import annotations
import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = "docs/results"
STATUS_CLASS = {"완료": "ok", "진행 중": "run", "검수 대기": "wait", "보류(사용자)": "hold", "할 일": "todo"}
IMG_RE = re.compile(r"!\[[^\]]*\]\(([^)\s]+)\)")


def parse_tasks(text: str) -> list[dict]:
    rows = []
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 3 or not re.fullmatch(r"T\d+", cells[0]):
            continue
        rows.append({"id": cells[0], "title": cells[1], "status": cells[2]})
    return rows


def _images(md: str) -> list[str]:
    return IMG_RE.findall(md)


def _summary(md: str, limit: int = 4) -> list[str]:
    lines = []
    for raw in md.splitlines():
        line = IMG_RE.sub("", raw).strip()
        if not line or line.startswith("#"):
            continue
        lines.append(re.sub(r"^[-*]\s+", "", line))
        if len(lines) >= limit:
            break
    return lines


def _img_src(path: str) -> str:
    if re.match(r"^(https?:|/|docs/)", path):
        return path
    return f"{RESULTS_DIR}/{path}"


def _review_items(review_md: str) -> list[tuple[bool, str]]:
    items = []
    for m in re.finditer(r"^\s*- \[([ xX])\]\s+(.+)$", review_md, re.M):
        items.append((m.group(1) != " ", m.group(2).strip()))
    return items


def render(rows: list[dict], results: dict[str, str], review_md: str) -> str:
    e = html.escape
    items = _review_items(review_md)
    open_n = sum(1 for done, _ in items if not done)
    if items:
        lis = "".join(
            f'<li class="{"done" if d else "open"}"><span class="box">{"✓" if d else ""}</span>'
            f"<span>{e(t)}</span></li>" for d, t in items)
        review_html = f'<ul class="review">{lis}</ul>'
    else:
        review_html = '<p class="empty">확인할 항목 없음</p>'

    cards = []
    for r in rows:
        md = results.get(r["id"], "")
        cls = STATUS_CLASS.get(r["status"], "todo")
        summ = "".join(f"<p>{e(s)}</p>" for s in _summary(md))
        shots = "".join(
            f'<a href="{e(_img_src(p))}"><img src="{e(_img_src(p))}" alt="{e(r["id"])} 캡처" loading="lazy"></a>'
            for p in _images(md))
        body = (summ or '<p class="empty">결과 없음</p>') + (f'<div class="shots">{shots}</div>' if shots else "")
        cards.append(
            f'<article class="card"><div class="top"><span class="id">{e(r["id"])}</span>'
            f'<span class="pill {cls}">{e(r["status"])}</span></div>'
            f'<h3>{e(r["title"])}</h3>{body}</article>')
    done_n = sum(1 for r in rows if r["status"] == "완료")
    return (TEMPLATE.replace("{{PROGRESS}}", f"{done_n}/{len(rows)} 완료")
            .replace("{{OPEN}}", str(open_n))
            .replace("{{REVIEW}}", review_html)
            .replace("{{CARDS}}", "".join(cards)))


TEMPLATE = """<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>트렌드피드 검토</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<style>
:root{--bg:#f5f6f8;--surface:#fff;--fg:#191f28;--sub:#4e5968;--muted:#8b95a1;--line:#e5e8eb;--soft:#eef0f3;
--ok:#1f8a4c;--ok-soft:#e3f4ea;--warn:#a8650a;--warn-soft:#fdf0dc;--accent:#3164d8;--accent-soft:#e8effd;color-scheme:light}
@media (prefers-color-scheme: dark){:root{--bg:#101318;--surface:#191d24;--fg:#e8ebef;--sub:#b3bac5;--muted:#7f8895;
--line:#2a3039;--soft:#242a33;--ok:#6fcf97;--ok-soft:#173023;--warn:#f2c46d;--warn-soft:#3a2d12;--accent:#7aa2f7;--accent-soft:#1c2740;color-scheme:dark}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font-family:"Pretendard Variable",Pretendard,system-ui,sans-serif;word-break:keep-all}
header,main{max-width:960px;margin:0 auto;padding:0 20px}
header{padding-top:24px}
h1{margin:0;font-size:24px}
header p{margin:4px 0 0;color:var(--sub);font-size:14px}
h2{font-size:17px;margin:28px 0 10px}
h2 small{color:var(--muted);font-weight:500;margin-left:6px}
.panel{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:12px 16px}
.review{list-style:none;margin:0;padding:0;display:grid;gap:8px}
.review li{display:flex;gap:10px;align-items:flex-start;font-size:15px;line-height:1.5}
.review .box{flex:none;width:20px;height:20px;border-radius:6px;border:1.5px solid var(--muted);display:grid;place-items:center;font-size:13px;margin-top:2px}
.review li.done{color:var(--muted);text-decoration:line-through}.review li.done .box{background:var(--ok-soft);border-color:var(--ok);color:var(--ok)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:12px;padding-bottom:40px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:14px 16px;display:grid;gap:6px;align-content:start}
.card h3{margin:0;font-size:16px;line-height:1.4}
.card p{margin:0;font-size:13.5px;line-height:1.5;color:var(--sub)}
.top{display:flex;justify-content:space-between;align-items:center}
.id{font-size:12px;font-weight:700;color:var(--muted)}
.pill{font-size:11.5px;font-weight:600;padding:2px 9px;border-radius:999px;background:var(--soft);color:var(--sub)}
.pill.ok{background:var(--ok-soft);color:var(--ok)}.pill.run{background:var(--accent-soft);color:var(--accent)}
.pill.wait,.pill.hold{background:var(--warn-soft);color:var(--warn)}
.shots{display:flex;gap:8px;overflow-x:auto;padding-top:4px}
.shots img{height:140px;width:auto;border-radius:8px;border:1px solid var(--line);display:block}
.empty{margin:0;font-size:13px;color:var(--muted)}
</style></head><body>
<header><h1>트렌드피드 검토</h1><p>{{PROGRESS}} · 확인 필요 {{OPEN}}건 · 원본은 TASKS.md, docs/results, docs/REVIEW.md. 갱신: <code>python tools/review.py</code></p></header>
<main>
<h2>확인 필요<small>REVIEW.md</small></h2>
<div class="panel">{{REVIEW}}</div>
<h2>작업</h2>
<div class="grid">{{CARDS}}</div>
</main>
</body></html>
"""


def _read(p: Path) -> str:
    return p.read_text(encoding="utf-8") if p.exists() else ""


def main() -> None:
    rows = parse_tasks(_read(ROOT / "TASKS.md"))
    results = {}
    for p in sorted((ROOT / RESULTS_DIR).glob("T*.md")):
        m = re.match(r"(T\d+)", p.name)
        if m:
            results[m.group(1)] = p.read_text(encoding="utf-8")
    (ROOT / "review.html").write_text(render(rows, results, _read(ROOT / "docs/REVIEW.md")), encoding="utf-8")
    print(f"review.html: Task {len(rows)}개")


if __name__ == "__main__":
    main()
