# 트렌드피드 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 매일 06:00 KST에 AI·앱 트렌드 피드를 만들어 아이폰 웹앱(PWA)으로 보여 준다. 지난 글 보관함과 검색도 제공한다.

**Architecture:**
- 데이터 쪽은 Python 파이프라인(`pipeline/`)이 맡는다. 흐름은 수집 → 중복 제거 → 섹션별 선택(14일 보충) → Gemini 요약 → JSON 발행이고, 결과는 `web/public/data/`에 쓴다.
- 화면 쪽은 Vite + Svelte + TypeScript 웹앱(`web/`)이 그 JSON을 읽는다. 검색과 저장은 폰 안에서 처리한다.
- GitHub Actions가 매일 파이프라인을 돌리고, 데이터와 상태를 커밋한 뒤, 웹앱을 빌드해 GitHub Pages에 배포한다.

**Tech Stack:**
- 파이프라인: Python 3.11, requests, feedparser, python-dateutil, pytest
- 웹앱: Node 24, Vite 6, Svelte 5, TypeScript, vite-plugin-pwa, vitest, @testing-library/svelte, Playwright(아이폰 크기 캡처)

**Spec:** `docs/specs/2026-12-06-trend-feed-design.md`

## Global Constraints

- 무료만 쓴다. 유료 API나 유료 서비스는 금지다.
- 시크릿은 환경변수와 GitHub Secrets로만 다룬다. 쓰는 키는 `GEMINI_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`다.
- Task마다 로컬 커밋을 한다(사용자 2026-12-06 "커밋은 해도 돼"). 푸시는 하지 않는다.
- 화면은 Pretendard, 라이트·다크 둘 다 지원한다. 화면 글은 한국어로 쓴다.
- 시각 언어는 토스 앱 스타일이다.
  - 흰 카드(다크 모드에서는 짙은 회색)
  - 크고 굵은 제목, 넓은 여백
  - 파란색은 포인트로만 쓴다
  - 하단 탭은 토스 스타일
- 제목은 사실형("누가 + 무엇을 했다")으로 쓴다. 질문형 제목은 금지다.
- 섹션 순서와 하루 개수는 다음과 같다.

  | 섹션 id | 섹션 | 하루 개수 |
  |---|---|---|
  | `try` | 오늘 써볼 것 | 1 |
  | `ai` | AI 트렌드 | 6~8 |
  | `app_update` | 앱 새 기능 | 5~6 |
  | `new_apps` | 신규 앱 | 10 |
  | `adoption` | 국내 도입 사례 | 1~2 |
  | `pm` | PM 실무 | 2~3 |

- 새 글이 모자라면 14일 안에서 아직 보여 주지 않은 글로 보충한다. 그래도 없으면 그 섹션을 숨긴다.
- "앱"의 범위는 아이폰 앱과 웹 서비스다. 개발자 전용 도구(라이브러리, CLI, 개발용 API)는 제외한다.
- 신규 앱은 전날까지 이미 보여 준 앱을 제외한다.
- 오프라인으로 저장하는 범위는 최근 14일 피드와 `index.json`이다.
- 상용 앱 수준 기준은 다음과 같다.
  - 안전 영역 처리, 홈 화면 아이콘
  - 스켈레톤 로딩, 이미지 크기 미리 잡기
  - 부드러운 전환, 당겨서 새로고침
  - 터치 영역 44pt 이상
  - 오프라인 표시
- PWA `start_url`과 `scope`는 `/trend-feed/`, Vite `base`도 `/trend-feed/`다.
- 작업 방식: 티켓마다 멈추지 않는다. 티켓마다 결과, QA 보고, 캡처를 `docs/results/`에 남긴다. 사용자 결정이 필요한 것은 `docs/REVIEW.md`에 쌓고, 임시 값으로 계속 진행한다.

## Review Focus

1. **출처 하나가 죽거나 형식이 바뀐 날:** 나머지 출처로 발행돼야 한다. 테스트는 Task 3 `test_collect_survives_dead_feed`.
2. **Gemini 실패, 한도 초과, 키 없음:** 원문 제목과 첫 문단으로 대신 채운 카드가 나와야 한다. 테스트는 Task 6 `test_summarize_falls_back_without_key`, `test_summarize_falls_back_on_bad_json`.
3. **글이 매우 적은 날:** 빈 섹션은 숨기고, 앱이 깨지지 않아야 한다. 테스트는 Task 5 `test_select_hides_empty_section`, Task 10 `TodayView hides section with no cards`.
4. **오늘 JSON이 아직 없을 때(크론 지연):** 가장 최근 날짜 피드를 보여 주고 "아직 오늘 피드 준비 중"을 표시해야 한다. 테스트는 Task 9 `loadLatestFeed falls back to latest date`.
5. **제목·요약 안의 HTML·스크립트:** 그대로 렌더링하지 말고 글자로 보여야 한다. 테스트는 Task 2 `test_validate_rejects_html_in_title`(정제), Task 10 `NewsCard renders title as text`.

---

## 파일 구조

```
트렌드피드/
  CLAUDE.md  TASKS.md  docs/REVIEW.md  docs/STATUS.md  docs/results/T??.md  docs/results/shots/
  .claude/agents/{planner,qa-reviewer}.md  .claude/commands/{next,handoff}.md
  tools/review.py                      # TASKS.md + results + REVIEW.md -> review.html
  pipeline/
    requirements.txt  pytest.ini
    trendfeed/
      config.py        # 섹션별 출처, 개수, 상수
      models.py        # Item, Card, DailyFeed 데이터클래스 + to_dict
      schema.py        # validate_feed(dict) -> list[str] 오류
      http.py          # 공유 requests 세션(UA, 타임아웃)
      sources/rss.py   # fetch_feed(url, section) -> list[Item]
      sources/apps.py  # fetch_producthunt(), fetch_appstore_new_entries()
      collect.py       # collect_all() -> dict[section, list[Item]]
      dedup.py         # dedup(items) -> list[Item]
      history.py       # History 로드/저장(state/history.json)
      select.py        # select_sections(...)
      summarize.py     # summarize_section(section, items) -> list[Card]
      images.py        # fill_images(cards)
      publish.py       # write_feed(feed, out_dir), rebuild_index(out_dir)
      notify.py        # send_telegram(text)
      main.py          # python -m trendfeed.main [--dry-run] [--date]
    tests/ ... fixtures/
  state/history.json  # 날짜를 넘는 "이미 보여 준 글·앱" 기록(커밋됨)
  web/
    package.json vite.config.ts tsconfig.json index.html playwright.config.ts
    public/data/{YYYY-MM-DD.json, index.json, dates.json}  public/icons/
    src/main.ts App.svelte
    src/lib/{types.ts, api.ts, store.ts, search.ts, format.ts}
    src/styles/theme.css
    src/components/{TabBar, Skeleton, OfflineBanner, PullToRefresh, SectionNav,
                    TryTodayCard, NewsSection, NewsCard, RankList, StoryCard, PersonPost}.svelte
    src/views/{TodayView, ArchiveView, SavedView, StudyView}.svelte
    tests/ (vitest)  e2e/shots.spec.ts (Playwright 캡처)
  .github/workflows/daily.yml
```

## 데이터 계약 (모든 Task가 공유)

```ts
type SectionId = 'ai' | 'app_update' | 'new_apps' | 'adoption' | 'pm';
interface Card {
  id: string;            // sha1(url)[:12]
  section: SectionId;
  title: string;         // 사실형, 글자만
  url: string;
  source: string;        // 표시용 출처명
  published: string | null;  // ISO
  image: string | null;
  tags: string[];
  summary?: string[];    // ai, app_update: 3줄
  why?: string;          // ai: 왜 중요한지
  terms?: { term: string; desc: string }[];  // ai
  changed?: string; tech?: string; domain?: string;   // app_update
  rank?: number; icon?: string | null; one_liner?: string; why_hot?: string; // new_apps
  company?: string; problem?: string; result?: string; lead?: string;      // adoption (+tech)
  author?: string; org?: string; points?: string[];                         // pm
  backfill?: boolean;    // 14일 보충 글이면 true
}
interface TryToday { name: string; icon: string | null; reason: string; link: string; card_id: string }
interface DailyFeed { date: string; generated_at: string; try_today: TryToday | null;
  sections: { id: SectionId; title: string; cards: Card[] }[] }
interface IndexEntry { id: string; date: string; section: SectionId; title: string;
  source: string; tags: string[]; text: string }   // text = 요약 합친 검색용 문자열
// dates.json: string[] 최신순
```

섹션 제목은 `{ai:"AI 트렌드", app_update:"앱 새 기능", new_apps:"요즘 뜨는 신규 앱", adoption:"국내 AI 도입 사례", pm:"PM 실무"}`다.

---

### Task 1: 프로젝트 뼈대와 작업 방식 파일

**Files:**
- Create: `CLAUDE.md`, `TASKS.md`, `docs/REVIEW.md`, `docs/STATUS.md`, `.claude/agents/planner.md`, `.claude/agents/qa-reviewer.md`, `.claude/commands/next.md`, `.claude/commands/handoff.md`, `tools/review.py`, `tools/test_review.py`, `.gitignore`
- 참고: `../데일리브리핑/CLAUDE.md`, `../데일리브리핑/.claude/**`, `../데일리브리핑/tools/board.py`

**Interfaces:**
- Produces: `python tools/review.py`를 실행하면 `review.html`이 만들어진다.
  - `parse_tasks(text) -> list[dict(id,title,status)]`
  - `render(rows, results: dict[id, md], review_md: str) -> str`
  - 결과 md의 `![](shots/x.png)` 이미지를 화면에 보여 준다.

- [ ] **Step 1:** `git init`을 실행한다(로컬만, 커밋은 하지 않는다). `.gitignore`에는 `node_modules/`, `web/dist/`, `__pycache__/`, `.env`, `review.html`, `web/test-results/`를 넣는다.
- [ ] **Step 2:** 데일리브리핑의 에이전트와 명령어 파일을 옮기고 이 프로젝트에 맞게 고친다.
  - `CLAUDE.md`: 스택, 명령, 규칙(Global Constraints), 작업 방식 "멈추지 않음 + `docs/results` + `REVIEW.md`"
  - `qa-reviewer.md`: 기존 검수 항목에 **피드 품질 점검**과 **아이폰 390px 캡처 점검**을 더한다.
  - `next.md`: PASS 후 사용자 확인 없이 다음 Task로 간다. 결과는 `docs/results/T??.md`에 쓴다.
- [ ] **Step 3:** `TASKS.md`에 이 계획의 Task 1~14를 `| ID | 제목 | 상태 |` 표로 적는다. 상태는 `할 일`, `진행 중`, `검수 대기`, `완료`, `보류(사용자)` 중 하나다.
- [ ] **Step 4:** 실패하는 테스트를 쓴다.
  - `tools/test_review.py::test_render_shows_status_and_screens`
    - 입력: T01 완료, 결과 md에 `![](shots/t01.png)` 포함
    - `assert 'T01' in html and 'shots/t01.png' in html and '완료' in html`
  - `test_render_lists_review_items`
    - 입력: REVIEW.md `- [ ] Gemini 모델 이름` 줄
    - `assert '<li' in html and 'Gemini 모델 이름' in html`
  - `test_render_escapes`
    - `assert '<script>' not in html`
- [ ] **Step 5:** `python -m pytest tools -q`를 실행한다. 기대 결과는 FAIL(모듈 없음).
- [ ] **Step 6:** `tools/review.py`를 구현한다.
  - 데일리브리핑 `board.py`를 바탕으로 한다.
  - 상단에 "확인 필요(REVIEW.md)" 목록을 둔다.
  - 아래에 Task 카드를 놓는다. 카드에는 상태, 결과 요약, 캡처 썸네일이 들어간다.
  - Pretendard, 라이트·다크를 지원한다.
- [ ] **Step 7:** `python -m pytest tools -q`를 실행한다. 기대 결과는 PASS.
- [ ] **Step 8:** 커밋한다. 메시지: `chore: 프로젝트 뼈대와 작업 방식 파일`

### Task 2: 피드 데이터 모델과 검증

**Files:**
- Create: `pipeline/trendfeed/{__init__,models,schema}.py`, `pipeline/requirements.txt`, `pipeline/pytest.ini`, `pipeline/tests/test_schema.py`, `pipeline/tests/fixtures/sample_feed.json`

**Interfaces:**
- Produces:
  - `Item(section: str, source: str, title: str, url: str, published: datetime|None, summary: str = "", extra: dict = {})`
  - `Card` 데이터클래스: 데이터 계약의 필드를 따른다.
  - `DailyFeed(date, generated_at, try_today, sections)`와 `.to_dict()`
  - `card_id(url) -> str`
  - `clean_text(s) -> str`: HTML 태그와 엔티티를 제거하고 공백을 정리한다.
  - `validate_feed(d: dict) -> list[str]`
  - `SECTION_ORDER = ["ai","app_update","new_apps","adoption","pm"]`
  - `SECTION_TITLES`: 위 데이터 계약의 섹션 제목

- [ ] **Step 1:** 실패하는 테스트를 쓴다(`pipeline/tests/test_schema.py`).
  - `test_sample_feed_is_valid`: `validate_feed(json.load(sample_feed.json)) == []`
  - `test_validate_flags_missing_title`: 카드에서 title을 빼면 `"title"`이 들어간 오류가 1개 나온다.
  - `test_validate_flags_wrong_section_order`: 섹션 순서가 SECTION_ORDER와 다르면 오류가 난다.
  - `test_validate_rejects_html_in_title`: title에 `<b>x</b>`가 있으면 오류가 난다.
  - `test_clean_text_strips_tags`: `clean_text("<p>A &amp; B</p>") == "A & B"`
  - `test_card_id_stable`: `card_id("https://a.com/x") == card_id("https://a.com/x")`이고 `len == 12`
- [ ] **Step 2:** `cd pipeline && python -m pytest -q`를 실행한다. 기대 결과는 FAIL.
- [ ] **Step 3:** models와 schema를 구현한다. `sample_feed.json`은 5개 섹션을 모두 담고, 각 섹션별 필드를 채운 카드를 1~2개씩 넣는다. `try_today`도 채운다.
- [ ] **Step 4:** 테스트를 실행한다. 기대 결과는 PASS.
- [ ] **Step 5:** 커밋한다.

### Task 3: 출처 검증과 RSS 수집

**Files:**
- Create: `pipeline/trendfeed/{config,http,collect}.py`, `pipeline/trendfeed/sources/{__init__,rss}.py`, `pipeline/tests/test_rss.py`, `pipeline/tests/test_collect.py`, `pipeline/tests/fixtures/*.xml`, `docs/sources.md`, `tools/check_sources.py`

**Interfaces:**
- Consumes: `Item`
- Produces:
  - `config.SOURCES: dict[SectionId, list[dict(url,name,filter?)]]`
  - `fetch_feed(url, section, name, session=None) -> list[Item]`. 실패하면 `[]`를 돌려준다.
  - `collect_all(session=None) -> dict[str, list[Item]]`. 앱 출처는 Task 4에서 붙인다.
  - `is_ai_topical(title) -> bool`. 데일리브리핑 `classify.py`의 영어·한국어 용어를 옮긴다.

- [ ] **Step 1:** `tools/check_sources.py`를 쓴다.
  - 설계 문서 6장의 후보 출처를 각각 실제로 요청한다.
  - 상태 코드, 항목 수, 최근 글 날짜를 표로 만들어 `docs/sources.md`에 쓴다.
  - 실행해서 살아 있는 출처만 `config.SOURCES`에 넣는다.
  - 죽은 출처와 대체 출처는 `docs/sources.md`에 이유와 함께 적는다.
- [ ] **Step 2:** 실패하는 테스트를 쓴다.
  - `test_fetch_feed_parses_fixture`: 테스트용 가짜 세션이 fixture XML을 돌려준다. 결과 Item 수, 제목, 링크, 날짜를 확인한다.
  - `test_fetch_feed_returns_empty_on_error`: 세션이 예외를 던지면 `[]`가 나온다.
  - `test_collect_survives_dead_feed`: 출처 2개 중 1개가 예외를 던져도 나머지 Item이 남는다.
  - `test_collect_filters_non_ai_for_filtered_sources`: `filter: "ai"`가 붙은 출처는 AI 관련 제목만 남는다.
  - `test_is_ai_topical_korean`: `"사내 챗봇 1년 운영기"`는 True, `"팬톤 올해의 색"`은 False
- [ ] **Step 3:** 테스트를 실행한다. 기대 결과는 FAIL.
- [ ] **Step 4:** 구현한다. 데일리브리핑 `sources/rss.py`의 날짜 파싱 방식을 따른다.
- [ ] **Step 5:** 테스트를 실행한다. 기대 결과는 PASS. 이어서 `python tools/check_sources.py`를 실행해 `docs/sources.md`가 생성되는지 확인한다.
- [ ] **Step 6:** 커밋한다.

### Task 4: 앱 출처(신규 앱·순위 신호)

**Files:**
- Create: `pipeline/trendfeed/sources/apps.py`, `pipeline/tests/test_apps.py`, fixtures
- Modify: `pipeline/trendfeed/collect.py`, `config.py`

**Interfaces:**
- Produces:
  - `fetch_producthunt(session=None) -> list[Item]`
    - `extra`에 `{"votes": int|None, "icon": str|None, "maker_url": str}`를 담는다.
    - 출처는 Product Hunt 공개 RSS/Atom 피드다. Task 3에서 검증한 주소를 쓴다.
  - `fetch_appstore_new_entries(prev_ids: set[str], session=None) -> list[Item]`
    - 출처는 Apple Marketing Tools 한국 무료 순위 JSON이다.
    - 전날 순위에 없던 앱만 돌려준다.
    - `extra`에 `{"app_id", "icon", "rank"}`를 담는다.
  - `is_dev_tool(title, summary) -> bool`
    - 개발자 전용 도구를 판정한다.
    - 키워드: `API`, `SDK`, `CLI`, `library`, `framework`, `developer`, `open-source`, `GitHub`, `IDE`, `라이브러리`, `개발자용`
  - `collect_all()`은 `new_apps` 키에 앱 출처를 합친다. 이때 `is_dev_tool`인 것은 뺀다.

- [ ] **Step 1:** 실패하는 테스트를 쓴다.
  - `test_producthunt_parses_fixture`
  - `test_appstore_returns_only_new_entries`: 이전 id 집합에 있는 앱은 제외된다.
  - `test_is_dev_tool_filters_sdk`: `"Acme SDK for agents"`는 True, `"Mira - 일정 정리 앱"`은 False
  - `test_collect_new_apps_excludes_dev_tools`
- [ ] **Step 2:** 테스트를 실행한다. 기대 결과는 FAIL.
- [ ] **Step 3:** 구현한다. 앱스토어 이전 순위 id는 `History.appstore_prev_ids`로 받는다(Task 5에서 저장).
- [ ] **Step 4:** 테스트를 실행한다. 기대 결과는 PASS.
- [ ] **Step 5:** 커밋한다.

### Task 5: 중복 제거, 기록, 섹션별 선택

**Files:**
- Create: `pipeline/trendfeed/{dedup,history,select}.py`, `pipeline/tests/test_dedup.py`, `test_history.py`, `test_select.py`

**Interfaces:**
- Produces:
  - `dedup(items) -> list[Item]`
    - URL 정규화(쿼리·프래그먼트 제거, 뒤쪽 슬래시 제거)로 같은 글을 묶는다.
    - 제목 토큰 자카드 유사도가 0.6 이상이면 같은 소식으로 본다. 묶인 출처 수는 `extra["coverage"]`에 담는다.
  - `History.load(path) -> History`, `.save(path)`
    - 필드: `shown: dict[card_id, date]`, `apps: dict[app_key, date]`, `appstore_prev_ids: list[str]`, `pool: dict[card_id, item_dict]`
    - `pool`은 최근 14일 미사용 후보다.
    - `prune(today)`는 14일보다 오래된 pool 항목을 지운다.
  - `COUNTS = {"ai": (6,8), "app_update": (5,6), "new_apps": (10,10), "adoption": (1,2), "pm": (2,3)}`
  - `select_sections(fresh: dict[str, list[Item]], history: History, today: date) -> dict[str, list[Item]]`
    - 점수는 `coverage*2 + 최신성(24시간 이내 1, 72시간 이내 0.5)`이다.
    - 같은 출처는 섹션당 2개까지만 넣는다.
    - 최댓값까지 채우고, 모자라면 `history.pool`에서 보충한다. 보충한 Item은 `extra["backfill"]=True`다.
    - `history.shown`에 있는 글과 `history.apps`에 있는 앱은 제외한다.
    - 결과가 0개인 섹션은 키를 빼서 숨긴다.
    - 선택하지 않은 신선한 글은 pool에 넣는다.
  - `mark_shown(history, selected, today)`

- [ ] **Step 1:** 실패하는 테스트를 쓴다.
  - `test_dedup_merges_same_url_with_utm`
  - `test_dedup_merges_similar_titles_and_counts_coverage`: coverage가 2가 된다.
  - `test_select_respects_max_counts`: ai에 후보 20개를 주면 8개가 선택된다.
  - `test_select_limits_same_source`
  - `test_select_backfills_from_pool_within_14_days`: pm 새 글 0개, pool에 3일 전 글 2개가 있으면 2개가 선택되고 `backfill`이 True다.
  - `test_select_ignores_pool_older_than_14_days`
  - `test_select_hides_empty_section`: adoption 후보와 pool이 모두 비어 있으면 `"adoption" not in result`
  - `test_select_excludes_previously_shown_apps`
  - `test_history_roundtrip`: save 후 load한 값이 같다.
- [ ] **Step 2:** 테스트를 실행한다. 기대 결과는 FAIL.
- [ ] **Step 3:** 구현한다.
- [ ] **Step 4:** 테스트를 실행한다. 기대 결과는 PASS.
- [ ] **Step 5:** 커밋한다.

### Task 6: Gemini 요약(섹션별 프롬프트와 대체 경로)

**Files:**
- Create: `pipeline/trendfeed/summarize.py`, `pipeline/trendfeed/prompts/{ai,app_update,new_apps,adoption,pm,try_today}.txt`, `pipeline/tests/test_summarize.py`

**Interfaces:**
- Consumes: `Item`, `Card`, `clean_text`, `card_id`
- Produces:
  - `summarize_section(section: str, items: list[Item], client=None) -> list[Card]`
  - `pick_try_today(cards: list[Card], client=None) -> TryToday | None`
  - `GeminiClient(api_key, model)`와 `.generate_json(prompt: str) -> dict|list`
    - REST 주소: `https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent`
    - `responseMimeType: application/json`을 쓴다.
    - 모델 이름은 환경변수 `GEMINI_MODEL`, 기본값은 `gemini-2.5-flash`다. `REVIEW.md`에 확인 항목으로 올린다.
  - `fallback_card(item) -> Card`: 키가 없거나 호출에 실패하면 쓴다. 제목은 원제목, summary는 원문 요약 첫 1~3문장이다.

- [ ] **Step 1:** 실패하는 테스트를 쓴다(가짜 client 사용).
  - `test_summarize_ai_maps_fields`: 가짜 응답의 summary 3줄, why, terms, tags가 Card로 옮겨진다.
  - `test_summarize_new_apps_sets_rank_in_order`: rank가 1..n이다.
  - `test_summarize_falls_back_without_key`: client가 None이고 키도 없으면 fallback 카드가 나오고 개수가 같다.
  - `test_summarize_falls_back_on_bad_json`: client가 예외를 던지면 fallback으로 바뀐다.
  - `test_titles_are_clean_text`: 응답 제목에 `<i>`가 있으면 제거된다.
  - `test_pick_try_today_returns_none_without_apps`
- [ ] **Step 2:** 테스트를 실행한다. 기대 결과는 FAIL.
- [ ] **Step 3:** 구현한다.
  - 프롬프트는 한국어로 쓴다.
  - "제목은 '누가 + 무엇을 했다' 사실형, 질문형 금지"를 넣는다.
  - 섹션별 출력 JSON 키는 데이터 계약을 따른다.
  - 원문에 없는 사실을 지어내지 않도록 지시하고, 입력 요약만 근거로 쓰게 한다.
  - 섹션 하나는 한 번의 호출로 처리한다(하루 6회 정도). 호출 간격은 4초 이상 둔다(무료 한도 고려).
- [ ] **Step 4:** 테스트를 실행한다. 기대 결과는 PASS.
- [ ] **Step 5:** 커밋한다.

### Task 7: 이미지, 발행, 파이프라인 실행

**Files:**
- Create: `pipeline/trendfeed/{images,publish,main}.py`, `pipeline/tests/test_images.py`, `test_publish.py`, `test_main.py`

**Interfaces:**
- Produces:
  - `fill_images(cards, session=None) -> None`
    - 이미 이미지가 있는 카드는 건너뛴다.
    - 원문 HTML의 `og:image`나 `twitter:image`를 가져온다. 상대 경로는 절대 경로로 바꾼다.
    - 요청 타임아웃은 5초, 실패하면 None으로 둔다.
  - `write_feed(feed: DailyFeed, out_dir: Path) -> Path`
    - `validate_feed`를 통과하지 못하면 예외를 낸다.
    - 같은 날짜 파일이 있으면 덮어쓴다.
  - `rebuild_index(out_dir) -> None`: 모든 날짜 JSON을 읽어 `index.json`(IndexEntry[])과 `dates.json`(최신순)을 만든다.
  - `run(today: date, out_dir: Path, state_path: Path, dry_run: bool, session=None, client=None) -> DailyFeed`
    - `dry_run`이면 Gemini 호출 없이 fallback을 쓰고 알림도 보내지 않는다.
  - CLI: `python -m trendfeed.main [--dry-run] [--date YYYY-MM-DD] [--out ../web/public/data] [--state ../state/history.json]`

- [ ] **Step 1:** 실패하는 테스트를 쓴다.
  - `test_fill_images_reads_og_image`
  - `test_fill_images_resolves_relative_url`
  - `test_fill_images_keeps_none_on_error`
  - `test_write_feed_rejects_invalid`
  - `test_rebuild_index_lists_dates_desc_and_entries`
  - `test_run_dry_run_end_to_end`: 가짜 세션과 fixture를 쓴다. 날짜 JSON, index, dates, history가 모두 생기고 validate 결과가 `[]`다.
- [ ] **Step 2:** 테스트를 실행한다. 기대 결과는 FAIL.
- [ ] **Step 3:** 구현한다.
- [ ] **Step 4:** 테스트를 실행한다. 기대 결과는 PASS. 이어서 실제 네트워크로 `cd pipeline && python -m trendfeed.main --dry-run`을 실행한다. 기대 결과는 `web/public/data/<오늘>.json`이 생기는 것이다. 섹션별 개수는 결과 파일에 기록한다.
- [ ] **Step 5:** 커밋한다. 단, 생성된 data 파일은 커밋하지 않는다.

### Task 8: 텔레그램 알림과 GitHub Actions

**Files:**
- Create: `pipeline/trendfeed/notify.py`, `pipeline/tests/test_notify.py`, `.github/workflows/daily.yml`
- Modify: `pipeline/trendfeed/main.py` (발행 후 알림, 실패 알림)

**Interfaces:**
- Produces:
  - `send_telegram(text, token=None, chat_id=None, session=None) -> bool`. 환경변수가 없으면 False를 돌려주고 호출하지 않는다.
  - `build_message(feed, page_url) -> str`. 형식은 `"오늘 피드 {n}개 · {AI 트렌드 첫 제목}\n{page_url}"`이다.
  - `PAGE_URL` 환경변수에서 페이지 주소를 읽는다.

- [ ] **Step 1:** 실패하는 테스트를 쓴다.
  - `test_send_telegram_skips_without_env`
  - `test_build_message_has_count_and_url`
  - `test_run_sends_failure_message_when_pipeline_raises`
- [ ] **Step 2:** 테스트를 실행한다. 기대 결과는 FAIL.
- [ ] **Step 3:** 구현한다. `daily.yml` 구성은 다음과 같다.
  - `schedule: cron "0 21 * * *"`와 `workflow_dispatch`
  - job 1:
    - Python 3.11 설치, pip install
    - `python -m trendfeed.main`(secrets를 env로 넘김)
    - `state/`와 `web/public/data/` 커밋 후 푸시(`github-actions[bot]`)
  - job 2:
    - Node 24, `npm ci`, `npm run build`
    - `actions/upload-pages-artifact`(web/dist), `actions/deploy-pages`
  - 권한: `contents: write`, `pages: write`, `id-token: write`
- [ ] **Step 4:** 테스트를 실행한다. 기대 결과는 PASS. 이어서 `python -c "import yaml,sys;yaml.safe_load(open('.github/workflows/daily.yml'))"`로 YAML을 확인한다(없으면 `pip install pyyaml`).
- [ ] **Step 5:** `docs/REVIEW.md`에 사용자가 할 일을 추가한다.
  - 저장소 `trend-feed`를 공개로 생성한다.
  - Secrets 3개(`GEMINI_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`)와 Variable `PAGE_URL`을 등록한다.
  - Pages 소스를 "GitHub Actions"로 설정한다.
- [ ] **Step 6:** 커밋한다.

### Task 9: 웹앱 뼈대, 테마, 데이터 불러오기

**Files:**
- Create: `web/package.json`, `vite.config.ts`, `tsconfig.json`, `index.html`, `playwright.config.ts`, `src/main.ts`, `src/App.svelte`, `src/styles/theme.css`, `src/lib/{types,api,format}.ts`, `src/components/{TabBar,Skeleton}.svelte`, `src/views/{TodayView,ArchiveView,SavedView,StudyView}.svelte`(자리만), `public/icons/*`, `tests/api.test.ts`, `e2e/shots.spec.ts`, `web/public/data/`(Task 2 sample을 `2026-12-06.json`으로 복사 + index, dates)

**Interfaces:**
- Consumes: 데이터 계약
- Produces:
  - `types.ts`: 데이터 계약 타입
  - `api.ts`
    - `loadDates(): Promise<string[]>`
    - `loadFeed(date): Promise<DailyFeed>`
    - `loadLatestFeed(today: string): Promise<{feed: DailyFeed, isToday: boolean}>`
    - `loadIndex(): Promise<IndexEntry[]>`
    - 기준 경로는 `import.meta.env.BASE_URL + 'data/'`다.
  - `format.ts`: `relTime(iso, now) -> "3시간 전"`, `koDate("2026-12-07") -> "12/7 (월)"`
  - `App.svelte`: 해시 라우팅(`#/today`, `#/archive`, `#/saved`, `#/study`)
  - `TabBar.svelte`
    - props: `current`
    - 탭 4개, 각각 아이콘과 이름
    - 높이 56px + `env(safe-area-inset-bottom)`
  - `theme.css` 토큰
    - `--bg:#f2f4f6; --card:#fff; --text:#191f28; --sub:#4e5968; --muted:#8b95a1; --blue:#3182f6; --line:#e5e8eb; --radius:20px`
    - 다크: `--bg:#101013; --card:#1e1e24; --text:#f2f4f6; --sub:#b0b8c1`
    - 제목 22/700, 본문 16/1.6, 카드 내부 여백 20px
  - npm scripts: `dev`, `build`, `test`(vitest run), `shots`(playwright: iPhone 14 크기 390×844, 라이트·다크, 화면별 png를 `../docs/results/shots/`에 저장)

- [ ] **Step 1:** `npm create vite@latest web -- --template svelte-ts`를 실행한다. 이어서 `npm i -D vite-plugin-pwa vitest @testing-library/svelte jsdom @playwright/test`와 `npx playwright install chromium`을 실행한다.
- [ ] **Step 2:** 실패하는 테스트를 쓴다(`tests/api.test.ts`, fetch를 가짜로 대체).
  - `loadLatestFeed falls back to latest date`: dates가 `["2026-12-06"]`이고 today가 `"2026-12-07"`이면 `isToday`가 false이고 `feed.date`가 `"2026-12-06"`이다.
  - `koDate formats weekday`: `koDate("2026-12-07") === "12/7 (월)"`
  - `relTime hours`
- [ ] **Step 3:** `cd web && npm test`를 실행한다. 기대 결과는 FAIL.
- [ ] **Step 4:** 구현한다.
  - `vite.config.ts`: `base:'/trend-feed/'`, VitePWA manifest(`name:"트렌드피드"`, `short_name:"트렌드"`, `display:"standalone"`, `start_url` / `scope`: `/trend-feed/`, `theme_color` `#f2f4f6`, 아이콘 192·512·maskable)
  - `index.html`: `apple-mobile-web-app-capable`, `apple-touch-icon`, `viewport-fit=cover`를 넣는다.
  - 아이콘은 SVG로 만든 뒤 sharp나 Playwright로 PNG로 변환한다.
- [ ] **Step 5:** `npm test`와 `npm run build`를 실행한다. 기대 결과는 PASS, 그리고 `dist/manifest.webmanifest`가 생기는 것이다. 이어서 `npm run shots`를 실행해 탭바가 있는 빈 화면 캡처를 확인한다.
- [ ] **Step 6:** 커밋한다.

### Task 10: 오늘 화면 (써볼 것, 뉴스 카드, 섹션 이동, 읽음)

**Files:**
- Create: `src/components/{SectionNav,TryTodayCard,NewsSection,NewsCard}.svelte`, `src/lib/store.ts`, `tests/{store,today}.test.ts`
- Modify: `src/views/TodayView.svelte`

**Interfaces:**
- Produces:
  - `store.ts`(localStorage 키 `tf:read`, `tf:saved`)
    - `isRead(id)`, `markRead(id)`
    - `isSaved(id)`, `toggleSaved(card: Card)`. 저장 시 카드 전체를 저장해서 오프라인 저장 탭에서도 보이게 한다.
    - `savedCards(): Card[]`
    - Svelte store `readIds`, `savedIds`
  - `NewsSection`
    - props: `title`, `cards: Card[]`
    - 첫 카드는 큰 이미지 카드, 나머지는 오른쪽 작은 썸네일 목록이다(뉴닉 배치).
  - `NewsCard`
    - props: `card`, `size: 'big'|'row'`
    - 탭하면 펼쳐진다.
      - ai: summary 3줄, why, terms, tags, 원문 링크
      - app_update: changed, tech, domain
    - 펼치면 `markRead` 한다.
    - 이미지 상자는 비율 16:9(big) 또는 72×72(row)로 고정하고, 이미지가 없으면 출처 이니셜을 넣은 회색 상자를 보여 준다.
  - `TryTodayCard`: 아이콘, 이름, 이유, "써보기" 버튼(새 탭)
  - `SectionNav`: 섹션 바로가기 칩을 둔다. sticky이고, 누르면 부드럽게 스크롤한다. 오른쪽에 `읽음 n/m`을 보여 준다.
  - TodayView 상단에는 `koDate`를 둔다. `isToday`가 false면 "오늘 피드 준비 중이에요 · 최근 피드를 보여 드려요" 띠를 보여 준다.

- [ ] **Step 1:** 실패하는 테스트를 쓴다.
  - `store toggles saved and persists`
  - `TodayView hides section with no cards`: 섹션이 없는 피드에서 해당 제목이 렌더링되지 않는다.
  - `NewsCard renders title as text`: 제목 `<img src=x onerror=alert(1)>`이 글자로 보이고 img 요소가 0개다.
  - `NewsCard expands and marks read`
  - `read counter counts expanded cards`
- [ ] **Step 2:** `npm test`를 실행한다. 기대 결과는 FAIL.
- [ ] **Step 3:** 구현한다. 카드 모서리, 여백, 글자는 theme 토큰만 쓴다. 터치 영역은 44px 이상이다. 펼침 전환은 Svelte `slide`(200ms)를 쓴다.
- [ ] **Step 4:** `npm test`를 실행한다. 기대 결과는 PASS. 이어서 `npm run shots`로 오늘 화면을 라이트·다크로 캡처한다. 결과는 `docs/results/T10.md`에 남긴다.
- [ ] **Step 5:** 커밋한다.

### Task 11: 순위, 긴 글, 커뮤니티 카드

**Files:**
- Create: `src/components/{RankList,StoryCard,PersonPost}.svelte`, `tests/sections.test.ts`
- Modify: `src/views/TodayView.svelte`

**Interfaces:**
- Produces:
  - `RankList`
    - props: `cards`(new_apps)
    - 각 행: rank 숫자(굵게, 파랑 1~3 / 회색 4~), icon 44px 둥근 사각형, name, one_liner, 탭하면 why_hot 펼침, "열기" 링크
  - `StoryCard`
    - props: `card`(adoption)
    - company 칩, 제목, lead, 그 아래 problem·tech·result 3단이 접혀 있다.
    - 접힌 부분은 아래로 흐려지는 그라데이션이고, "이어서 보기" 버튼으로 펼친다(토스피드 방식).
  - `PersonPost`
    - props: `card`(pm)
    - 상단: 이니셜 아바타, author · org, 상대 시간
    - 제목, points 번호 목록, 원문 링크 카드(출처·제목)
    - 하단: 저장 버튼
  - 모든 카드에 저장 버튼(`toggleSaved`)을 둔다.

- [ ] **Step 1:** 실패하는 테스트를 쓴다.
  - `RankList shows ranks in order`
  - `RankList highlights top 3`
  - `StoryCard collapsed until 이어서 보기`
  - `PersonPost shows author and 3 points`
  - `backfill card shows 지난 글 badge`: `backfill`이 true인 카드에 "지난 글" 뱃지가 보인다.
- [ ] **Step 2:** 테스트를 실행한다. 기대 결과는 FAIL.
- [ ] **Step 3:** 구현한다.
- [ ] **Step 4:** 테스트를 실행한다. 기대 결과는 PASS. 이어서 shots로 섹션별 캡처를 남긴다.
- [ ] **Step 5:** 커밋한다.

### Task 12: 보관함, 검색, 저장 탭

**Files:**
- Create: `src/lib/search.ts`, `tests/search.test.ts`
- Modify: `src/views/{ArchiveView,SavedView}.svelte`

**Interfaces:**
- Produces:
  - `search(index: IndexEntry[], q: string, filters: {section?: SectionId, tag?: string}) -> IndexEntry[]`
    - 대소문자와 공백을 무시한다.
    - 공백으로 나눈 모든 단어가 `title + tags + text + source`에 들어 있어야 한다(AND).
    - 날짜 최신순으로 정렬한다.
  - `topTags(index, n=12) -> string[]`
  - ArchiveView
    - 상단: 검색창, 섹션 칩, 태그 칩
    - 검색어가 없으면 날짜별 묶음 목록이다(날짜를 누르면 그날 피드 열기 `#/archive/2026-12-06`).
    - 검색어가 있으면 결과 목록이다. 결과를 누르면 그날 피드의 해당 카드로 이동하고 펼친다.
  - SavedView: `savedCards()`를 최신 저장 순으로 보여 준다. 오프라인에서도 보인다.

- [ ] **Step 1:** 실패하는 테스트를 쓴다.
  - `search matches korean words across fields`: "금융 AI"가 title "토스 AI 상담"이고 tags에 "금융"이 있는 항목과 매칭된다.
  - `search requires all words`
  - `search filters by section`
  - `topTags counts frequency`
- [ ] **Step 2:** 테스트를 실행한다. 기대 결과는 FAIL.
- [ ] **Step 3:** 구현한다.
- [ ] **Step 4:** 테스트를 실행한다. 기대 결과는 PASS. 이어서 shots로 보관함·검색 결과·저장 탭을 캡처한다.
- [ ] **Step 5:** 커밋한다.

### Task 13: 오프라인, 당겨서 새로고침, 완성도 다듬기

**Files:**
- Create: `src/components/{OfflineBanner,PullToRefresh}.svelte`, `src/lib/offline.ts`, `tests/offline.test.ts`
- Modify: `vite.config.ts` (workbox runtimeCaching), `src/App.svelte`, `TodayView.svelte`

**Interfaces:**
- Produces:
  - `offline.ts`
    - `datesToPrecache(dates: string[], n=14) -> string[]`
    - `precacheRecent(): Promise<void>`: 앱이 시작되면 최근 14일 JSON, `index.json`, `dates.json`을 fetch해서 캐시를 채운다.
  - workbox 설정
    - `data/*.json`: StaleWhileRevalidate
    - 외부 이미지: CacheFirst, 최대 300개, 14일
    - 앱 셸: precache
  - `OfflineBanner`: `navigator.onLine`이 false면 상단에 "오프라인 · 저장된 피드를 보고 있어요"를 띄운다.
  - `PullToRefresh`
    - 맨 위에서 70px 이상 당기면 `onrefresh`를 호출한다(피드를 다시 불러옴).
    - 스피너를 보여 준다.
  - 다듬기 항목
    - 첫 로딩 스켈레톤(카드 모양 3개)
    - 탭 전환 fade 150ms
    - `prefers-reduced-motion`이면 애니메이션을 끈다.
    - 상단 safe-area 패딩

- [ ] **Step 1:** 실패하는 테스트를 쓴다.
  - `datesToPrecache takes latest 14`
  - `OfflineBanner shows when offline`
  - `PullToRefresh triggers after threshold`
- [ ] **Step 2:** 테스트를 실행한다. 기대 결과는 FAIL.
- [ ] **Step 3:** 구현한다.
- [ ] **Step 4:** 테스트를 실행한다. 기대 결과는 PASS. 이어서 다음을 확인한다.
  - `npm run build && npx vite preview`를 띄운 상태에서 Playwright로 오프라인 전환(`context.setOffline(true)`) 후 새로고침해도 오늘 피드가 보이는지 확인하는 테스트를 `e2e/offline.spec.ts`에 둔다.
  - 캡처를 남긴다.
- [ ] **Step 5:** 커밋한다.

### Task 14: 전체 실행 점검과 검토 자료

**Files:**
- Modify: `docs/REVIEW.md`, `docs/STATUS.md`, `docs/results/T14.md`

- [ ] **Step 1:** 실제 출처로 파이프라인을 실행한다.
  - `GEMINI_API_KEY`가 있으면 일반 실행, 없으면 `--dry-run`이다.
  - 섹션별 개수, 보충 여부, 이미지 채움 비율을 기록한다.
- [ ] **Step 2:** `npm run build`를 실행한 뒤 `npm run shots`로 실제 데이터 화면 전체를 캡처한다(라이트·다크).
- [ ] **Step 3:** qa-reviewer에게 피드 품질 점검을 맡긴다.
  - 무작위 카드 5개의 요약이 원문과 맞는지
  - 중복이 있는지
  - 이미지 깨짐
  - 질문형 제목이 섞였는지
  - 상용 앱 기준 체크리스트
- [ ] **Step 4:** `python tools/review.py`를 실행해 `review.html`을 만든다. 이어서 `docs/REVIEW.md` 맨 위에 "사용자 검토 순서"를 적는다.
  - 화면 → 피드 품질 → 임시로 정한 값 → 사용자 할 일(배포)
- [ ] **Step 5:** 커밋한다.
