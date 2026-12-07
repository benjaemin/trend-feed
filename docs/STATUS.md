# 트렌드피드 진행 기록 (세션 인수인계)

다음 세션은 이 파일 → `TASKS.md` → 해당 `docs/results/T??.md` 순서로 읽는다. 계획은 `docs/superpowers/plans/2026-12-06-trend-feed.md`.

## 최근 기록
- 2026-12-06: T01 완료. CLAUDE.md, TASKS.md, 에이전트·명령 파일, `tools/review.py`(review.html 생성)를 만들었다. 다음은 T02(피드 데이터 모델과 검증).
- 2026-12-07: T01~T14 완료(브랜치 build/v1, 로컬 커밋만, 푸시 안 함). T14에서 실제 출처 드라이런과 QA를 했다(`docs/results/T14.md`, `T14-qa.md`, QA FAIL). 다음은 최종 리뷰와 수정 단계(QA 발견 사항 수정), 그 뒤 사용자 검토(`docs/REVIEW.md` 맨 위 "사용자 검토 순서")와 배포(사용자 할 일).
- 2026-12-07: 최종 리뷰 반영(C1~C3, I1~I9, fix-now 항목). 중복 제거(id 쿼리 보존, 같은 소식 묶기), 섹션 범위 규칙 필터, 요약 호출 안의 LLM 판정(keep/reject/dup_of), 같은 날 재실행 동일 결과, Gemini 다시 시도·대체 알림, 잘못된 카드 1장만 빼기, 출처별 수집 로그, 순위 10 줄바꿈, 다시 열면 오늘 피드, e2e 고정 데이터·고정 시계. 12-07 재생성 수치는 `docs/results/T14.md` "최종 검토 반영". 남은 것: 실제 Gemini 실행 확인(키 필요), M7·M12, 그 뒤 사용자 검토와 배포.
- 2026-12-07: 키 없는 경로를 기본으로 바꿨다(사용자는 Gemini 키를 받지 않는다). 원문 본문을 받아(trafilatura) 앞 문장·바뀐 점·도입 사례 칸·PM 요점·앱 한 줄을 뽑는다(`pipeline/trendfeed/extract.py`). Gemini는 선택. 12-06 데모 피드는 지웠다. 결과는 `docs/results/fix-no-llm.md`.
