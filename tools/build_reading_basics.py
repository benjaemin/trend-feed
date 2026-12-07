"""기초 읽을거리 목록 만들기.

docs/design/study/reading-{plan,ai,dev}.json(후보) -> pipeline/trendfeed/data/reading_basics.json(순서 확정 목록)
                                                  + web/src/lib/reading-topics.json(공부 탭 주제 칩)

순서(설계 2026-12-07): 분야를 기획 -> AI -> 개발로 돌린다. 분야 안에서는 주제 순서대로 주제별 첫 후보(★)를 먼저,
그다음 바퀴에 둘째 후보를 낸다. 한 분야가 끝나면 남은 분야끼리 돈다.
verified=true만 쓴다. 같은 주소는 먼저 나온 한 번만 쓰고, 그 주제는 다음 후보로 넘어간다.
id는 주소 해시라 후보가 늘어 다시 만들어도 같은 글은 같은 id다(history.reading_shown과 폰의 읽은 글 기록이 id를 쓴다).

다시 만들기: python tools/build_reading_basics.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "docs" / "design" / "study"
BASICS = ROOT / "pipeline" / "trendfeed" / "data" / "reading_basics.json"
TOPICS = ROOT / "web" / "src" / "lib" / "reading-topics.json"

TRACKS = ["기획", "AI", "개발"]
FILES = {"기획": "reading-plan.json", "AI": "reading-ai.json", "개발": "reading-dev.json"}
LETTER = {"기획": "p", "AI": "a", "개발": "d"}
_LEARN_PREFIX = re.compile(r"^\s*(?:이 글에서\s*)?알게 되는 것\s*[:：]\s*")

# 공부 탭 주제 칩에 쓰는 짧은 이름(목업 ③). 없는 주제는 ':' 앞이나 전체 이름을 쓴다.
SHORT = {
    "기획 전체 흐름": "전체 흐름",
    "PRD 작성법·구성요소": "PRD",
    "정책서 작성법": "정책서",
    "화면설계서·스토리보드": "화면설계서",
    "기능 명세·요구사항 정의서": "기능 명세",
    "유저스토리와 인수 조건": "유저스토리",
    "문제 정의: 5 Whys, JTBD": "문제 정의",
    "사용자 인터뷰·리서치 기초": "리서치",
    "우선순위 프레임워크": "우선순위",
    "지표 설계: NSM, AARRR, 가드레일": "지표",
    "A/B 테스트 기초": "A/B 테스트",
    "로드맵과 OKR": "로드맵·OKR",
    "출시: QA, 릴리즈 노트": "출시",
    "회고·포스트모템": "회고",
    "AI 기능 기획": "AI 기능 기획",
    "LLM 기본: 토큰, 컨텍스트 윈도우, temperature": "LLM 기본",
    "추론(reasoning) 모델 vs 일반 모델": "추론 모델",
    "모델 선택: 프론티어/소형/오픈 웨이트, 비용·지연·품질, 벤치마크": "모델 선택",
    "프롬프트 엔지니어링 → 컨텍스트 엔지니어링": "컨텍스트 엔지니어링",
    "RAG: 임베딩, 벡터DB, 청킹, 리랭킹": "RAG",
    "프롬프트 vs RAG vs 파인튜닝 선택": "파인튜닝",
    "툴 호출(function calling), 구조화 출력": "툴 호출",
    "AI 에이전트: 루프, 플래닝, 멀티 에이전트": "에이전트",
    "MCP / 에이전트 프로토콜": "MCP",
    "코딩 에이전트, 바이브코딩": "코딩 에이전트",
    "멀티모달·실시간 음성 AI": "멀티모달",
    "온디바이스 AI": "온디바이스",
    "LLM 평가(eval): 골든셋, LLM-as-judge": "평가(eval)",
    "할루시네이션, 가드레일, 프롬프트 인젝션": "가드레일",
    "비용·지연 최적화: 캐싱, 라우팅, 증류": "비용 최적화",
    "메모리·개인화": "메모리",
    "AI 제품 UX 패턴": "AI UX",
    "AI 규제·데이터: 개인정보, 저작권, 한국 AI 기본법": "AI 규제",
    "서비스 구조: 클라이언트·서버·DB": "서비스 구조",
    "API: 요청/응답, 스펙, 상태/에러 코드": "API",
    "데이터베이스·SQL 기초": "DB·SQL",
    "로그인·인증·권한": "인증·권한",
    "개발 환경과 배포: dev/staging/prod": "배포 환경",
    "앱 출시: 심사, 강제 업데이트, 웹뷰/네이티브": "앱 출시",
    "Git·브랜치·PR·코드 리뷰": "Git·PR",
    "일정·공수 산정, 스프린트, 기술 부채": "일정·공수",
    "버그 리포트·티켓 작성": "버그 리포트",
    "성능: 캐시, 로딩 속도": "성능",
    "푸시 알림 구조": "푸시 알림",
    "이벤트 로그/데이터 트래킹 설계": "이벤트 로그",
}


def short(topic: str) -> str:
    return SHORT.get(topic) or topic.split(":")[0].strip() or topic


def load(src: Path) -> list[dict]:
    rows: list[dict] = []
    for track in TRACKS:
        p = Path(src) / FILES[track]
        if p.exists():
            rows.extend(json.loads(p.read_text(encoding="utf-8")))
    return rows


def _id(track: str, url: str) -> str:
    return f"b-{LETTER[track]}-" + hashlib.sha1(url.strip().encode("utf-8")).hexdigest()[:8]


def _entry(r: dict) -> dict:
    track = r["track"]
    return {
        "id": _id(track, r["url"]),
        "track": track,
        "topic_no": int(r["topic_no"]),
        "topic": r["topic"].strip(),
        "title": r["title"].strip(),
        "source": r["source"].strip(),
        "url": r["url"].strip(),
        "published": r.get("published") or None,
        "learn": _LEARN_PREFIX.sub("", r.get("learn") or "").strip(),
    }


def _track_order(rows: list[dict], used: set[str]):
    """한 분야의 글을 바퀴 순서로 하나씩 낸다. 주제별 대기열에서 이미 쓴 주소는 건너뛴다."""
    queues: dict[int, list[dict]] = {}
    for r in rows:  # 파일 순서 = 주제 안 순위(첫 후보가 ★)
        queues.setdefault(int(r["topic_no"]), []).append(r)
    order = sorted(queues)
    while any(queues[t] for t in order):
        for t in order:
            q = queues[t]
            while q and q[0]["url"].strip() in used:
                q.pop(0)
            if q:
                yield q.pop(0)


def build(rows: list[dict]) -> list[dict]:
    rows = [r for r in rows if r.get("verified") is True and r.get("track") in LETTER and r.get("url")]
    used: set[str] = set()
    gens = [_track_order([r for r in rows if r["track"] == t], used) for t in TRACKS]
    out: list[dict] = []
    while gens:
        for g in list(gens):
            r = next(g, None)
            if r is None:
                gens.remove(g)
                continue
            used.add(r["url"].strip())
            out.append(_entry(r))
    return out


def topics(basics: list[dict]) -> dict[str, list[dict]]:
    """분야별 주제 목록(주제 번호 순). 공부 탭 '거친 주제' 칩과 기초 진행 줄의 분모가 된다."""
    out: dict[str, list[dict]] = {t: [] for t in TRACKS}
    for track in TRACKS:
        seen: dict[int, str] = {}
        for b in basics:
            if b["track"] == track:
                seen.setdefault(b["topic_no"], b["topic"])
        out[track] = [{"no": n, "topic": seen[n], "short": short(seen[n])} for n in sorted(seen)]
    return out


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="build_reading_basics")
    ap.add_argument("--src", default=str(SRC))
    ap.add_argument("--basics", default=str(BASICS))
    ap.add_argument("--topics", default=str(TOPICS))
    a = ap.parse_args(argv)
    basics = build(load(Path(a.src)))
    _write(Path(a.basics), basics)
    _write(Path(a.topics), topics(basics))
    counts = {t: sum(b["track"] == t for b in basics) for t in TRACKS}
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(f"기초 읽을거리 {len(basics)}개 " + ", ".join(f"{t} {n}" for t, n in counts.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
