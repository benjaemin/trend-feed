---
description: TASKS.md에서 Task 하나를 골라 구현하고 QA 검수 후 사용자 확인 없이 다음으로 진행
argument-hint: "[Task ID, 비우면 다음 할 일]"
---

Task 하나를 처리한다. 대상: $ARGUMENTS (비어 있으면 `TASKS.md`에서 첫 `할 일`).

1. `CLAUDE.md`, `TASKS.md`, 계획 문서(`docs/superpowers/plans/2026-12-06-trend-feed.md`)의 해당 Task, `docs/STATUS.md`의 맨 위 기록만 읽는다.
2. 사용자만 할 수 있는 Task(저장소 생성, 시크릿, Pages 설정)면 구현하지 말고 `보류(사용자)`로 바꾼다. `docs/REVIEW.md` "사용자 할 일"에 단계별로 적고 다음 Task로 간다.
3. 상태를 `진행 중`으로 바꾼다. 기능 코드는 테스트 먼저(실패 확인 → 구현 → 통과). 범위 밖은 건드리지 않는다.
4. 구현이 끝나면 상태를 `검수 대기`로 바꾸고 `docs/results/T<NN>.md`를 쓴다: 만든 것, 테스트 요약, 캡처(`![](shots/<파일>.png)`), 정한 임시값.
5. `qa-reviewer` 서브에이전트에게 이 Task ID로 검수를 맡긴다. 보고를 결과 파일의 `## QA`에 붙인다.
6. FAIL이면 고치고 5번을 다시. PASS면 상태를 `완료`로 바꾼다.
7. 사용자 결정이 필요한 것은 `docs/REVIEW.md`에 `- [ ] <결정> (임시값: ...)`로 추가하고, 임시값으로 계속 진행한다.
8. `python tools/review.py`로 검토 화면을 갱신하고 로컬 커밋한다(푸시 금지).
9. **사용자 확인을 기다리지 않고** 다음 `할 일` Task로 바로 간다. 더 없으면 결과를 한 줄로 알린다.
