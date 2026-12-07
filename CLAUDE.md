# 트렌드피드

매일 06:00 KST에 AI·앱 트렌드 피드를 만들어 아이폰 웹앱(PWA)으로 보여 준다. 지난 글 보관함과 검색도 제공한다.
목적: 사용자(서비스 기획자)가 하루 5분으로 트렌드를 따라가는 것.

## 스택
- 파이프라인: Python 3.11, requests, feedparser, python-dateutil, pytest (`pipeline/`)
- 웹앱: Node 24, Vite 6, Svelte 5, TypeScript, vite-plugin-pwa, vitest, Playwright (`web/`)
- 요약: Gemini 무료 등급 (`GEMINI_API_KEY`). 알림: 텔레그램 (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`)
- 발행: GitHub Pages, 실행: GitHub Actions cron 06:00 KST
- PWA `start_url`·`scope`·Vite `base`는 `/trend-feed/`

## 구조
- `docs/specs/` 설계, `docs/superpowers/plans/` 구현 계획(Task 1~14)
- `TASKS.md` 작업판, `docs/results/T??.md` Task별 결과, `docs/results/shots/` 캡처
- `docs/REVIEW.md` 사용자 확인 목록, `docs/STATUS.md` 인수인계
- `tools/review.py` → `review.html` (작업 상태, 결과, 캡처, 확인 목록을 한 화면에)

## 명령
- 도구 테스트: `python -m pytest tools -q`
- 파이프라인 테스트: `cd pipeline && python -m pytest -q`
- 웹앱 테스트: `cd web && npm test`
- 검토 화면 갱신: `python tools/review.py` → `review.html`
- 화면 확인(헤드리스 스크린샷):
  `"/c/Program Files/Google/Chrome/Application/chrome.exe" --headless=new --disable-gpu --hide-scrollbars --window-size=390,844 --virtual-time-budget=5000 --screenshot=<출력.png> "file:///<절대경로>.html"`

## 규칙 (Global Constraints)
- 무료만 쓴다. 유료 API·서비스 금지.
- 시크릿은 환경변수·GitHub Secrets로만. 코드·문서에 하드코딩 금지.
- 기능 코드는 테스트 먼저(실패 확인 → 구현 → 통과).
- 커밋은 Task마다 로컬로 한다. **푸시는 하지 않는다.**
- 화면은 Pretendard, 라이트·다크 둘 다. 화면 글과 사용자 문서는 한국어.
- 시각 언어는 토스 앱 스타일: 흰 카드(다크는 짙은 회색), 크고 굵은 제목, 넓은 여백, 파란색은 포인트로만, 토스식 하단 탭.
- 제목은 사실형("누가 + 무엇을 했다"). 질문형 금지.
- 섹션 순서와 하루 개수: `try` 1 / `ai` 6~8 / `app_update` 5~6 / `new_apps` 10 / `adoption` 1~2 / `pm` 2~3.
- 새 글이 모자라면 14일 안의 안 본 글로 보충, 그래도 없으면 섹션 숨김.
- "앱" = 아이폰 앱 + 웹 서비스. 개발자 전용 도구는 제외. 신규 앱은 전날까지 보여 준 앱 제외.
- 오프라인 저장 범위: 최근 14일 피드와 `index.json`.
- 상용 앱 수준: 안전 영역, 홈 화면 아이콘, 스켈레톤 로딩, 이미지 크기 미리 잡기, 부드러운 전환, 당겨서 새로고침, 터치 영역 44pt 이상, 오프라인 표시.

## 작업 방식: 멈추지 않음
- Task 사이에 사용자 확인을 기다리지 않는다. 한 번에 Task 하나, 끝나면 바로 다음 Task.
- 시작하면 TASKS.md 상태를 `진행 중`, 구현이 끝나면 `검수 대기`로 바꾼다.
- `qa-reviewer`로 검수한다. FAIL이면 고치고 다시. PASS면 `완료`.
- Task가 끝나면 `docs/results/T<NN>.md`를 쓴다: 만든 것, 테스트 요약, 캡처(`![](shots/<파일>.png)`), 정한 임시값.
- 사용자 결정이 필요한 것은 `docs/REVIEW.md`에 `- [ ] <결정> (임시값: ...)`로 쌓고, 임시값으로 계속 진행한다.
- 사용자만 할 수 있는 일(저장소 생성, 시크릿 등록, Pages 설정)은 건너뛰고 `보류(사용자)`로 둔다. REVIEW.md "사용자 할 일"에 적는다.
- Task마다 `python tools/review.py`로 검토 화면을 갱신하고, 로컬 커밋한다.
- 세션 인수인계는 대화가 아니라 이 파일·TASKS.md·docs/results·docs/STATUS.md로 한다(`/handoff`).
