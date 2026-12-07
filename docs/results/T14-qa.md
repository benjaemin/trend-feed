### QA 2026-12-07 (T14 Step 3 피드 품질 점검) — FAIL

대상: `web/public/data/2026-12-07.json` (29장 + try_today). 비교: `2026-12-06.json`.
전제: `--dry-run` 피드라 요약은 원문 앞 문장 발췌다. 영어 요약, why/terms 없음은 "알려진 dry-run 한계"로만 적고 실패로 세지 않았다.

- 테스트: web 83/83, pipeline 89/89, tools 4/4 통과. 실패 없음.

## 피드 품질

### 1. 요약-원문 — PASS (일부 확인 못 함)
- 무작위 5장, 시드 `random.Random(20261207).sample(cards, 5)`.
- ai `294380d1fa5d` Ash (HF 블로그)
  - 요약이 빈 배열이라 대조할 내용 자체가 없다. 제목은 원문 제목과 같다. 알려진 한계.
- adoption `b620991c7368` (네이버 D2)
  - 요약 3문장이 원문 본문 앞부분(세션 소개, 발표 내용, 발표 대상, 목차)과 일치한다. 원문에 없는 내용은 없다.
  - 원문 제목은 "…그대로 믿고 계신가요?"였는데 카드에서는 `?`가 빠졌다. 4번 항목 참고.
- ai `4e02ed2490cf` (Verge), new_apps `1611ebde7afe` DockDoor Pro, `6d0ddb35ac2a` Little Guard
  - 원문이 403 / Cloudflare 차단이라 확인 못 함. 차단을 우회하는 호출은 하지 않았다.
  - 카드 텍스트는 RSS와 Product Hunt 태그라인 형태이고 제목·URL은 서로 맞는다.
- 숫자·인물이 지어진 사례는 확인된 범위에서 없다. 5장 중 확인 가능한 것은 1장 반, 나머지는 확인 못 함.

### 2. 중복 — FAIL
- 같은 url, 같은 id, 같은 제목: 29장 모두 고유. 12-06 대비 new_apps 겹침도 없다(url, id, 제목 모두). try_today도 12-06 Spyfolio와 다르다.
- 같은 사건이 둘 이상 있는 경우 (실패):
  - Jensen Huang 청문회·조사 건이 ai 섹션에 3장이다: `8925283b2a21`, `b60826091ad0`, `4e02ed2490cf`.
  - Yo 앱 재출시 건이 app_update에 2장이다: `69cd96645768` (Verge)와 `82746d557295` (TechCrunch).

### 3. 이미지 — FAIL (실패 4 / 19)
- non-null `image`는 19개, `icon`은 0개다. new_apps와 try_today의 image·icon은 모두 null이라 형식은 맞다.
- 요청 결과(HEAD, 안 되면 GET): 15개는 200이고 image/png나 image/jpeg였다. 아래 4개가 실패다.
  - 403 text/html — TechCrunch 3개 (hotlink 또는 봇 차단 추정, 브라우저에서는 다를 수 있음)
    - `.../Nvidia-CEO-Jensen-Huang-Senate-hearings.png?resize=1200,687`
    - `.../Screenshot-2026-12-03-at-8.48.32-AM.png?resize=1200,796`
    - `.../yo-logo-phone.jpg?resize=1200,800`
  - 200이지만 `application/octet-stream` — blog.google 이미지 1개 (`cc1f9018dde7`)
    - 바이트는 `RIFF…WEBP`라 실제 이미지다. content-type만 틀렸으니 `<img>`로는 보일 가능성이 높다.
- T14 캡처에서는 TechCrunch 이미지(Huang 카드)가 보여, 실제 브라우저에서는 열린다. 서버 쪽 요청 기준으로는 실패로 센다.
- 이미지가 없는 카드는 모두 `null`이다.

### 4. 질문형 제목 — FAIL (1건, 의심 1건)
- `?`로 끝나거나 `일까/할까/는?` 꼴인 제목은 정규식으로 0건이다.
- 확정 실패: adoption `b620991c7368` "AI가 만든 결과를 그대로 믿고 계신가요"
  - "~가요" 질문 어미다. 원문의 `?`만 떼어 낸 형태다. 사실형이 아니다.
- 의심(판정 보류): ai `4e02ed2490cf` "Trump is flip-flopping on Jensen Huang — or is he" 는 `?` 없는 수사 의문이다.

### 5. 섹션 개수·HTML — PASS
- 개수: try 1, ai 8, app_update 6, new_apps 10, adoption 2, pm 3. 모두 CLAUDE.md 범위 안이다.
- HTML 태그·엔티티: 제목, summary, one_liner 전체에서 0건이다.
- 참고: pm `43488b28ee37` 제목에 이모지 🎙️가 있다.

## 아이폰 390px (기존 캡처, 재촬영 안 함)
본 캡처: `docs/results/shots/T14-today-full-light.png`, `T14-today-full-dark.png`, `T14-skeleton-light.png`, `T14-ptr-pull-light.png`, `T14-nav-dark.png`. 모두 1170px 폭(390@3x)이다.

- 안전 영역: 하단 탭이 홈 바 영역 위에 놓이고 상단 내용도 가려지지 않는다. 정적 이미지라 노치 기기 실측은 부분 확인이다.
- 터치 영역 44pt: 일부 미달 의심
  - "써보기" 버튼은 높이 약 108px = 36pt로 44pt 미만이다.
  - 북마크 아이콘은 보이는 크기가 작고 실제 hit 영역은 이미지로 확인 못 함.
  - 하단 탭은 충분하다.
- 스켈레톤: `T14-skeleton-light.png`에서 큰 이미지 블록과 썸네일 자리가 잡혀 있고 헤더·탭도 유지된다. OK.
- 이미지 크기 미리 잡기: 썸네일·히어로 자리가 고정돼 있다. 전체 캡처에서 일부 썸네일이 빈 회색으로 보이지만(라이트 Sierra, Qwen 등), 레이아웃은 튀지 않는다.
- 가로 스크롤·잘림: 가로 스크롤은 안 보인다. 본문 제목 말줄임은 의도된 것으로 보인다.
- 파란색은 포인트로만: "오늘 써볼 것" 라벨, "써보기" 버튼, "열기" 버튼, 탭 선택색에만 쓰였다. OK.
- 라이트·다크: 둘 다 있고 대비는 양호하다.
- 당겨서 새로고침: `T14-ptr-pull-light.png`에서 상단 화살표 표시가 보인다. 실제 동작은 확인 못 함.
- 부드러운 전환, 오프라인 표시, 홈 화면 아이콘: 정적 이미지로는 확인 못 함.
- 레이아웃 결함 2건
  - "요즘 뜨는 신규 앱" 10위의 순위 숫자 "10"이 두 줄로 쪼개져 "1 / 0"으로 보인다 (라이트·다크 모두).
  - 도입 사례 카드 2장은 이미지가 없는데도 큰 회색 빈 블록이 위에 남는다.
- 풀페이지 캡처 중간에 하단 탭이 떠 있는 것은 fixed 요소의 캡처 한계로 보고 결함으로 세지 않았다.

## 기타 발견

### 주제 적합성 (표본 판단, 일부는 제목과 태그라인 기준)
- ai 8장 중 AI 제품·모델·서비스 5장
  - 해당: `294380d1fa5d` Ash, `6c7d117aaa8b` Sierra와 Codex, `dbb2285f26a4` Qwen 4, `cc1f9018dde7` Gemini API, `84099a80f39a` Odyssey(world model 회사 인터뷰, 경계선)
  - 비해당 3장: Huang 청문회·SEC 건 `8925283b2a21`, `b60826091ad0`, `4e02ed2490cf`. 정치·법적 이슈이고 AI 제품 얘기가 아니다.
- app_update 6장 중 기존 앱의 새 기능은 1장
  - `522bd8ee1c33` Fortnite Infinite(게임 모드 추가)만 근접하다.
  - Yo 재출시 2장 `69cd96645768`, `82746d557295`은 재출시라 경계선이다.
  - 비해당 3장: `866d785c3f82` Apple 케이스 소재(하드웨어), `ce39e` Indie App Spotlight `ce3904bb0403`(앱 소개), `9f1aa043d0e6` 삼성중공업 해양 데이터센터(앱 아님).
- new_apps 10장 중 Mac 전용이 5장: `50d956f9e8ec` Deskora, `563b71aebb9f` Padistry, `a2756ad2728e` HideTheRest, `6d0ddb35ac2a` Little Guard, `1611ebde7afe` DockDoor Pro.
  - 판단 근거는 태그라인에 "Mac"이 있고 슬러그가 같다는 점이다. 페이지는 403이라 확인 못 함.
  - 아이폰 앱 또는 웹 서비스로 볼 만한 것은 `b0f2ff4a678a` Writer Mode, `901bf67fa6a6` Taonest, `19d07a3ea16f` Toat, `adfe612fc7c1` Notion Notetaker 정도다.
  - `359be97eb696` arewepostquantum.com은 웹 서비스지만 개발자 성향이 있다.
  - 사양상 범위 밖인 Mac 전용이 절반이라 신규 앱 섹션 필터를 점검해야 한다.
- 빈 요약: ai `294380d1fa5d`, `dbb2285f26a4`는 summary가 빈 배열이다(dry-run 한계지만 카드에 글이 없다).
- 12-06 신규 앱에도 "Quantum Guard for Mac"이 있어 Mac 전용 유입은 하루만의 일이 아니다.

## 요약
- 통과: 요약-원문(일부 확인 못 함), 섹션 개수와 HTML.
- 실패: 중복(같은 사건 2건), 이미지(4/19), 제목 형식(질문형 1건).
- 주요 이슈: Huang 3장과 Yo 2장 중복, 질문형 adoption 제목, 신규 앱 Mac 전용 5장, 순위 "10" 줄바꿈, 이미지 없는 카드의 큰 빈 블록.
