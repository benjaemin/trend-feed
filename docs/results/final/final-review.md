# Final review — trend-feed, be40635..2ab97e0 (branch build/v1)

Reviewer: final code review (opus). Read-only. I did the review in four passes: the pipeline source, the workflow, the web source and the tests. I did not page through the 825KB diff; I read the files at HEAD 2ab97e0 directly (the working tree is clean at that commit).

Evidence I gathered myself:
- `cd pipeline && python -m pytest -q`: 89 passed. `cd web && npm test`: 83 passed in 10 files.
- I ran an in-memory `collect_all → dedup → select_sections` against live sources, with a fresh `History()` and nothing written to disk.
- I probed `fetch_feed` + `dedup` on AI타임스 and 블로터.
- I probed `clean_text`/`validate_feed` with escaped-markup titles.
- I computed title-overlap scores on the 12-06 and 12-07 feeds.
- I viewed `T14-adoption-light.png`.

---

## Strengths

- **Clean pipeline decomposition.** The stages are collect → dedup → select → summarize → images → publish → notify. Each stage is a small pure-ish module with injected `session` and `client`, so the 89 pytest cases run in 0.6 s with no network.
- **Real failure isolation.**
  - Each source fetch swallows its own errors.
  - The App Store baseline is not wiped when the fetch fails (`main.py:37`).
  - The Gemini fallback is per section, and `_log_fallback` logs only the exception class and HTTP status.
  - The Gemini key goes in a header, not the URL, and `GeminiClient.__repr__` hides it.
  - Telegram errors print only the class name.
  - I found no path that logs a secret.
- **The data contract is enforced at the boundary.** `validate_feed` runs before every write. Card ids are deterministic (`sha1(url)[:12]`), so reruns and the index line up.
- **Safe rendering throughout the web app.**
  - There is no `{@html}` anywhere. Search highlighting is done with segments (`search.ts:39`).
  - Every external link has `rel="noopener noreferrer"`.
  - Card URLs must start with `http`, so `javascript:` cannot reach `href`.
- **Offline design is well thought through.**
  - `dates.json` and `index.json` are NetworkFirst with a 3 s timeout. Day files are SWR. Both share the `tf-data` cache with `offline.ts`.
  - `precacheRecent` never overwrites a stored day file and prunes anything older than 14 days.
  - SPA-fallback HTML is never cached as JSON.
  - The cache:'no-cache' plus Pages max-age interaction was reasoned about and is correct.
- **R9 routing is clean.**
  - `#/day/<date>?card=<id>` is parsed by a pure, tested `parseHash`.
  - The view key excludes `focusId`, so changing focus does not remount.
  - Focus re-scrolls after the 200 ms slide. StoryCard moves focus to the first expanded label.
- **Toss-style polish.** The UI has a skeleton, a pull-to-refresh that works with iOS rubber-banding (non-passive `touchmove` only while pulling), reduced-motion support, and 44 px hit areas via `::after`. An e2e test proves the "열기" and save hit boxes do not overlap.
- **Process discipline.** There is a ruling ledger, deferred minors are tracked, and the T14 QA was honest (FAIL, with ids). That made this review much faster.

---

## Issues

### Critical (Must Fix)

#### C1. `dedup.normalize_url` drops the query string, so every `?idxno=` source collapses to its single oldest article
- **Where:** `pipeline/trendfeed/dedup.py:15-18` (`normalize_url`), used at `:52`. The representative is chosen at `:64` (`min` by published date, so the oldest).
- **What:** AI타임스 and 블로터 use `.../news/articleView.html?idxno=NNN`. With the query stripped, all 50 items normalize to the same URL and merge into one group. The group's representative is the oldest article in the feed.
- **Verified:**
  - `fetch_feed(AI타임스)` returns 50 items, and `dedup` returns 1 item: the 2026-12-04 "오픈AI, 연환산 매출…" article.
  - 블로터 also returns 50 → 1: the 12-04 "[어바웃 삼성重] 해양 데이터센터…".
  - That is exactly the off-topic, stale 블로터 card in the 12-07 app_update section.
  - AI타임스 vanished from 12-07 entirely, because its one survivor was already shown on 12-06. It is absent from the pool too.
  - The ledger has this as a T5 deferred minor ("dedup drops query ids"). It is not minor: it deletes the only Korean AI news source, and every day it promotes the stalest 블로터 article.
- **Fix:** Keep the query string, dropping only tracking parameters:
  ```python
  q = [(k, v) for k, v in parse_qsl(p.query) if not k.lower().startswith(("utm_", "fbclid", "gclid", "ref"))]
  return f"{scheme}://{netloc}{path}" + (f"?{urlencode(sorted(q))}" if q else "")
  ```
  Add a test with two `articleView.html?idxno=` URLs that must stay separate, keeping the existing utm test.

#### C2. Section scope is not enforced anywhere: off-topic ai, non-feature app_update, Mac-only new_apps
QA found ai 3/8 off-topic, app_update 1/6 real features, and new_apps 5/10 Mac-only. The spec defines "앱" as iPhone apps plus web services, a [사용자 결정].

Root causes:
- **ai:**
  - `config.py:17-18`. TechCrunch AI and The Verge AI are category feeds with no filter. Editors tag politics, legal and party stories about AI companies as AI: the Huang hearing/SEC/Trump stories, and on 12-06 "Brooklyn art space … Palantir party".
  - A title keyword filter cannot catch these, because the titles look newsworthy.
- **app_update:**
  - `config.py:23-25`: The Verge's whole-site `rss/index.xml`, all of 9to5Mac (deals, buying guides, hardware rumours) and all of 블로터 (`allArticle.xml`), each with no filter.
  - No "app feature" classifier exists at all. (C1 adds the stale 블로터 pick.)
- **new_apps:**
  - `collect.py:22` applies only `is_dev_tool`. Nothing checks the platform.
  - The Product Hunt taglines literally say "Mac": "…over your Mac desktop", "…your Mac trackpad", "A Mac Dock…".
- **Gemini does not fix any of this.**
  - Selection (`main.py:41`) runs before the LLM.
  - The prompts (`prompts/*.txt`) only say "summarize these". They have no keep/reject or duplicate output, so Gemini will produce a polished Korean summary of a Mac app or a Senate hearing.

Fix. Two layers, both cheap:
1. **Deterministic, so it also works on fallback days.**
   - `is_desktop_only(title, summary)` for new_apps: matches `\b(mac|macos|menu ?bar|windows|desktop|chrome extension)\b` and does not match `\b(ios|iphone|ipad|web|mobile|android)\b`. This catches 5/5 on 12-07 and Quantum Guard on 12-06.
   - An `app_update` include/exclude title filter on the general feeds (The Verge index, 9to5Mac, 블로터):
     - Include: `app|앱|update|업데이트|feature|기능|adds|launch|rolls out|ios|android|추가|출시`.
     - Exclude: `deal|% off|\$\d+|sale|할인|vs\.?|which should you buy|review|report:|rumou?r|case|band`.
   - Configure it as `"filter": "app"` in `config.py`, and give `collect.py` a filter registry.
2. **LLM screen in the same call, so there is zero extra quota.**
   - Over-select candidates in `select_sections`: about hi+50% (ai 12, app_update 9, new_apps 15, adoption 3, pm 4).
   - Extend each section prompt with `"keep": bool` and `"reject": "off_topic|not_app_feature|desktop_only|dev_tool|duplicate"`, plus `"dup_of": idx`, together with the section definition from spec §4.2.
   - In `run()`, drop rejected items and trim to `hi` in the original rank order. Renumber `rank` for new_apps.
   - Then call `mark_shown`. Mark rejected items as shown (or keep a `rejected` set) so the pool does not offer them again tomorrow.
   - On the fallback path, trim to `hi` with no screen.
   - This keeps about 7 calls a day, the same as today.

#### C3. Same-story duplicates are never merged (Huang ×3, Yo ×2 on 12-07; OpenAI/Anthropic cryptography ×3 on 12-06)
- **Where:** `dedup.py:11` and `:52`. The test is title-token Jaccard ≥ 0.6 over raw tokens, stopwords included.
- **What:** Headlines from different outlets about one story score 0.1–0.35, so nothing merges. `MAX_PER_SOURCE` (`select.py`) does not help, because the duplicates come from different sources. Coverage stays 1, so "multiple sources covered it", the spec's first ranking criterion (§4.2), never fires either.
- **Measured** on the 12-06 and 12-07 ai/app_update cards, using non-stopword tokens of the title plus the first summary sentence:
  - Every true-duplicate pair except Yo shares ≥3 content tokens: crypto pairs share 7, 6 and 6; one Huang pair shares 4.
  - Every unrelated pair shares ≤2.
- **Gemini:** it cannot fix this unless asked. It only sees what selection already picked.
- **Fix:**
  - Deterministic fallback: merge when ≥3 shared non-stopword tokens over title plus first summary sentence, or Jaccard ≥ 0.6. Add a fixture test using the 12-06 crypto titles.
  - Primary: the `dup_of` field from C2's screen. That catches Yo, and the remaining Huang pairs, which no lexical rule will.
  - Optional: a per-section cap of one card per shared person-name bigram ("Jensen Huang").

### Important (Should Fix)

#### I1. A second run on the same date is not idempotent: it publishes leftovers
- **Where:** `main.py:28-66`, `select.py:110-117`.
- **What:** `mark_shown` stamps every published card with `today`. A re-run for the same date then blocks all of them and publishes the next-best items, overwriting the first feed. Ids in `index.json` and links in Telegram change, and the first picks are lost for good.
- **When it happens:** This is likely on deploy day. If the first `workflow_dispatch` runs with a mistyped `GEMINI_API_KEY`, it falls back to English. The user fixes the key and re-runs, and gets a worse feed.
- **Fix:** At the start of `run()`, before `select_sections`, drop the shown and apps entries whose value is `today`:
  ```python
  history.shown = {k: v for k, v in history.shown.items() if v != today_iso}
  ```
  Do the same for `apps`. Also skip overwriting `appstore_prev_ids` when today's run already set it, for example by storing `appstore_prev_date`. Add `test_rerun_same_day_reselects_same_cards`.

#### I2. Gemini failure is silent and never retried; an all-fallback feed is reported as success
- **Where:** `summarize.py:44-58` (no retry, `timeout: float = 60` at `:24`), `:201-216`, `main.py:88`.
- **What:**
  - One 429, 5xx or timeout turns a whole section into English first-sentence cards.
  - `gemini-2.5-flash` with thinking on a 10-item JSON can approach 60 s.
  - The model name and real output are unverified (R12, REVIEW).
  - If the model is wrong or retired, every day silently degrades, and Telegram still says "오늘 피드 29개 · <English title>".
- **Fix:**
  - Make `summarize_section` return or record whether it fell back.
  - Retry once on 429, 5xx and timeouts. Honour `Retry-After`, or back off 20–30 s.
  - Raise the timeout to 120 s. Consider `thinkingConfig.thinkingBudget: 0` for speed and quota.
  - Append to the Telegram text "요약 대체 n/6 섹션" when any section fell back while a key was present.
  - Note: Google has cut free-tier quotas before. Verify the current RPD for the chosen model in AI Studio before launch, and keep calls at or below about 7 a day. The C2 design adds none.

#### I3. One malformed title kills the whole day's feed
- **Where:** `publish.py:22-24` raises on any validation error. `models.py:27-33` `clean_text` strips tags and then unescapes once.
- **Verified:**
  - `clean_text("Why &lt;think&gt; tags matter")` returns `"Why <think> tags matter"`, which is rejected.
  - `clean_text("AT&amp;amp;T")` returns `"AT&amp;T"`, which is rejected.
  - Double-escaped entities are common in WordPress feeds, and `<think>` is common in AI headlines.
- **Effect:** One such title raises in `write_feed`. That causes no feed, a failure alert, and yesterday stays up. This violates Review Focus #1 ("출처 하나가 … 나머지로 발행돼야 한다").
- **Fix:**
  - Make `clean_text` loop unescape and strip until a fixed point. As a last resort, replace `<` and `>` with `‹›`.
  - Make `write_feed` drop individual invalid cards with a stderr line, instead of raising. Raise only on structural errors.
  - Svelte renders text safely anyway.

#### I4. Empty summaries persist with Gemini, and the prompt invites hallucination for them
- **Where:** `summarize.py:120/125/129` (fallback `sents[:3]` of an empty RSS description), `_payload` at `:174-179`, `prompts/ai.txt` ("summary: … 정확히 3줄").
- **What:**
  - Hugging Face blog items, such as Ash and Qwen 4, have no RSS description, so the card expands to nothing.
  - With Gemini, the model gets only a title but is ordered to write exactly 3 lines. It either invents content, which contradicts the no-invention rule, or returns nothing.
- **Fix:**
  - `images.py` already GETs every article page for `og:image`. Extract `og:description` or `<meta name="description">` in the same fetch, and run it before `summarize_section` for items whose summary is empty. That costs no extra requests for items that also lack an image.
  - Change the prompts to say: "입력 요약이 비어 있으면 summary는 1줄, why는 빈 문자열."

#### I5. `_title` strips "?" and thereby turns questions into "?"-less questions that pass every check
- **Where:** `summarize.py:72-77`, specifically `:74` and `:76`.
- **What:**
  - On the fallback path, "AI가 만든 결과를 그대로 믿고 계신가요?" becomes "…믿고 계신가요". That is still a question, and now looks broken.
  - On the Gemini path, an LLM title like "…일까요?" is stripped first, so the `"?" in t` guard never fires.
- **Fix:**
  - Add `_is_question(t)`, matching a trailing `?`, Korean endings `(까요?|나요|가요|ㄹ까|을까|는가|니)$`, and English `^(why|how|what|is|are|can|should|will|does|do)\b|, or is (he|she|it)$`.
  - On the LLM path, reject a question title and use the original.
  - On the fallback path, do not strip the "?": an honest question is better than a malformed one. Optionally, down-rank question titles in selection when `client is None`.

#### I6. The rank "10" wraps to two lines, every day
- **Where:** `web/src/components/RankList.svelte:144` sets `grid-template-columns: 20px 44px …`. `.rank` (`:154-162`) is 17px bold tabular, so "10" is about 21 px wide.
- **Why it matters:** new_apps always has 10 rows, so the defect appears in every feed.
- **Fix:** Use a `24px` column and add `white-space: nowrap` to `.rank`. Extend the existing overlap e2e to assert that `.rank` height is at most 44 px for row 10.

#### I7. An app resumed from the background keeps showing yesterday's feed
- **Where:** `web/src/views/TodayView.svelte:46-60`. Data loads only on mount or when `date` changes. There is no `visibilitychange` or `pageshow` handler anywhere in `src/`.
- **What:** iOS standalone PWAs are often resumed rather than relaunched. Opening the app on the morning commute shows yesterday's "오늘 12/6" until the user thinks to pull. To the user this looks like the spec's anti-goal "출근길에 피드가 아직 안 올라와 있는 것", even though the feed exists. The same applies when the app was opened before 06:00 and showed the "준비 중" banner.
- **Fix:** In TodayView (today mode only), on `visibilitychange` to visible, call `refresh()` if `load.kind !== 'ready' || !load.isToday || load.feed.date !== todayKst()`. Add a vitest that dispatches `visibilitychange`.

#### I8. The e2e suite is bound to live data and the wall clock (already broken on 12-07)
Every date- or data-dependent spot I found:
- `e2e/shots.spec.ts:159-160, 173-174, 179-180`: hard-coded 12-06 card ids for expanded-ai/app, newapps and adoption-expanded. The `ENRICH` keys (`:45-80`) are the same ids; they are harmless but dead.
- `e2e/shots.spec.ts:102-105`: expects exactly 10 new_apps rows. This is a ledger minor and data-dependent.
- `e2e/shots.spec.ts:207`: "저장 탭 채움" reads `data/2026-12-06.json`.
- `e2e/offline.spec.ts:26`: expects the "최근 피드를 보여 드려요" banner. That only holds when the latest data date is not today's real date.
- `e2e/helpers.ts:19`: `warmUp` waits for `2026-12-06.json` in `tf-data`. It breaks once 12-06 falls out of the newest 14 dates, or when the user deletes the demo data (REVIEW step 8). It is used by offline.spec and publish.spec.
- `e2e/publish.spec.ts:31` reads `2026-12-06.json`. `:52` expects the initial title to match `/12\/6/`, which has been false since 12-07 data was added. It was masked in T14 because the `publish` project depends on light and dark, which failed.
- Unit tests (vitest and pytest) have no wall-clock dependence; dates are passed explicitly. Good.

Fix:
- Give e2e its own fixture data directory, for example `web/e2e/fixtures/data/{dates,index,2026-12-06}.json` with known ids and 10 new_apps.
- Copy it over `dist/data` in the `webServer` command (`npm run build && node e2e/use-fixture.mjs && vite preview …`).
- Freeze the page clock per test with `page.clock.setFixedTime(...)`: `2026-12-07T00:00:00+09:00` for the banner case, and `2026-12-06T…` for the same-day case.
- Make `publish.spec` derive "yesterday" from the fixture.
- Once the bot rewrites `public/data` daily, local e2e must not read it.

#### I9. Dead or failed sources are invisible (this is how C1 hid)
- **Where:** `collect.py:26-27` (`except: continue`), `sources/rss.py:142`, `sources/apps.py:55,79`, `images.py:62`.
- **What:** The run log is one line. A source that 404s forever, or (as C1 showed) contributes 1 of 50 items, leaves no trace.
- **Fix:**
  - `collect_all` prints a `[collect] <name>: <n> items` or `<name>: FAIL <ExcClass> <status>` line per source to stderr.
  - `fill_images` prints `filled x/y`.
  - Add "출처 실패 n" to the Telegram message when n > 0.
  - This also closes the T7 deferred minor and the T14 phase-A observation.

### Minor (Nice to Have)

#### M1. The freshness window is shifted by about 27 h
- **Where:** `select.py:16` and `:59`. `now` defaults to 23:59 UTC of the KST date, but the cron runs at 21:00 UTC the previous day.
- **Effect:** The "24 h" bonus window lies in the future, and "72 h" is really about 45 h.
- **Fix:** In `main.py:41`, pass `now=datetime.now(timezone.utc)`.

#### M2. Naive KST pubDates are read as UTC
- **What:** AI타임스 and 블로터 give `2026-12-06 21:53:42` with no zone, which lands 9 h in the future. `relTime` clamps it to "방금".
- **Fix:** Add a per-source `"tz": "Asia/Seoul"` in config, applied in `rss._parse_date` when the date is naive.

#### M3. The cron is at minute :00, GitHub's most congested slot
- **Where:** `daily.yml:5`.
- **Fix:** Something like `"40 20 * * *"` (05:40 KST) gives margin for delays. Note that `today_kst()` still yields the right date. The spec target is 06:00, so this is the user's call; record it in REVIEW.

#### M4. Workflow robustness gaps
- **Where:** `daily.yml:42` pushes without `git pull --rebase`, so a race with a user push fails the job.
- **Also:**
  - Telegram "success" is sent before the commit, push and deploy.
  - There is no `if: failure()` alert step for failures before `main()`, such as in `pip install`.
  - The `git pull` at `:54` is redundant.
- **Fix:** Rebase before pushing. Move the success notification to a final step after `deploy-pages`. Add a failure step.

#### M5. Code pushes don't redeploy Pages
- **What:** Only the cron and dispatch triggers deploy, so a UI fix waits until 06:00.
- **Fix:** Add `push: branches: [main]` with `if: github.event_name != 'push'` on `update-data`, and make `deploy` run with `if: always() && needs.update-data.result != 'failure'`. Alternatively, document "run daily manually after pushing".

#### M6. Unbounded or heavy files
- **history.json:** about 218 KB after 2 days with 262 pool items, written `indent=1` (`history.py:77`) and committed daily, for roughly 20–60 MB of git history a year.
- **index.json:** about 12 KB/day now, and more with Korean Gemini text, for roughly 5–9 MB a year. It is fetched with no-cache on every launch; it gets a 304 when unchanged.
- **Fix now:** Write history compact (`separators=(",",":")`) and trim pool `summary` to about 300 chars.
- **Later:** Shard the index by month.

#### M7. The image cache stores opaque responses without `purgeOnQuotaError`
- **Where:** `web/sw-routes.ts:26-35`.
- **Why:** Chromium pads each opaque entry, so 300 entries can exhaust quota. Safari is less affected.
- **Fix:** Add `expiration.purgeOnQuotaError: true`.

#### M8. `pick_try_today` with Gemini may pick an app_update news card
- **Where:** `summarize.py:227-250`.
- **What:** The "써보기" link then goes to an article, not an app.
- **Fix:** Pass only new_apps candidates, or app_update cards whose URL is an App Store or app domain.

#### M9. The demo dry-run feeds ship by default and are not in `state/`
- **What:** The 12-06 and 12-07 feeds are English fallback text with Mac apps and duplicates. They sit in the archive permanently. Day 1 may also republish the same items, because a fresh `state/` has not seen them.
- **Fix:** Make REVIEW step 8, deleting the demo data, the default rather than optional. That requires I8 first, because e2e currently depends on that data.

#### M10. `is_ai_topical` substring false positives
- **Where:** `classify.py:31`.
- **What:** Substring matches such as `token` (auth token), `agent` (user-agent), `model` (data modeling) and `eval` (medieval, retrieval) let non-AI posts into adoption, which is filtered by title. Ledger T3.
- **Fix:** Use word-boundary regexes with the same plural and hyphen handling already used for the short terms.

#### M11. new_apps "rank" is effectively recency
- **What:** Product Hunt votes are always `None` (`apps.py:52`). App Store new entries have `published=None`, so they sort last and never surface unless Product Hunt has fewer than 10 items. The spec ranks by "화제성"; REVIEW logs the score formula but not this consequence.
- **Fix:** Add a one-line note to REVIEW, or give App Store new entries a fixed recency bonus.

#### M12. `SavedView` renders `href=""` for a saved card with an empty url
- **Where:** `SavedView.svelte:49`. Ledger T12.
- **Fix:** Fall back to `undefined`. Cosmetic.

---

## Deferred-minor triage (ledger)

| Task | Minor | Verdict | Reason |
|---|---|---|---|
| T1 | escape test strength | leave | Rendering is safe by construction (no `{@html}`); the vitest "renders title as text" test exists. |
| T1 | raw markdown in summary | leave | Gemini output is plain text; fallback leaks are cosmetic. |
| T2 | unhashable section id | leave | Validator-only robustness; ids come from our code. |
| T2 | url http prefix | leave | Already enforced (`schema.py:27`). |
| T3 | classify substring false positives | **fix now** | Cheap; affects adoption topicality (M10), and is part of the C2 wave. |
| T3 | rss naive datetimes | leave (partly fixed) | R13 normalizes to UTC. The KST offset remains as M2, which is optional. |
| T3 | 요즘IT feed-level date | leave | Handled as age-unknown by R13. |
| T3 | check_sources dead entries / Mind the Product reason / fragile flag | leave | Tooling only. |
| T3 | classify.py line-ending churn | leave (done) | `.gitattributes` `* text=auto eol=lf` exists. |
| T4 | private rss helper imports, inline `json` import, cross-imported test helpers | leave | Style only. |
| T4 | `is_dev_tool` over-filters consumer apps mentioning "API" | leave | It loses some candidates; there are 47 available, so 10 are filled. Revisit with the C2 LLM screen. |
| T5 | backfill can be about 28 days old | leave (fixed) | `select.py` checks published ≥ cutoff on the pool path. |
| T5 | `app_key` "" for non-Latin titles | leave (fixed) | Falls back to `url:`. |
| T5 | prune crashes on corrupt dates | leave (fixed) | try/except in `prune`. |
| T5 | dedup drops query ids | **fix now** | Critical C1: whole Korean sources collapse to their oldest article. |
| T5 | the same app from Product Hunt and the App Store is not merged | leave | App Store entries never reach the top 10 today (M11). |
| T6 | silent except in summarize | leave (fixed) | `_log_fallback`. Surfacing it to the user is I2. |
| T6 | try_today '?' check | leave | Present (`summarize.py:246`). |
| T6 | json fence strip | leave | `responseMimeType: application/json` makes fences unlikely; a one-line strip is optional. |
| T6 | no 429 retry | **fix now** | I2; first real Gemini use is on launch day. |
| T7 | fill_images failures not counted or logged | **fix now** | Part of I9 observability; trivial. |
| T8 | success alert before deploy | leave | Documented in REVIEW; M4 if convenient. |
| T8 | no failure alert for pre-main steps | **fix now** | Three-line `if: failure()` step; otherwise a broken dependency install fails silently every morning. |
| T8 | redundant git pull | leave | Harmless. |
| T8 | REVIEW deploy steps assume no origin and a clean tree | leave | User-run steps; add "git status clean?" if editing REVIEW anyway. |
| T9 | api 404 under SPA fallback | leave (fixed) | `api.ts:128-134`. |
| T9 | dark `--tab-inactive` contrast | leave (fixed) | REVIEW notes `#7e8794`. |
| T9 | Skeleton `role=status` | leave (fixed) | e2e uses role status "불러오는 중". |
| T9 | tsconfig include e2e | leave (fixed) | Included. |
| T9 | index.html `%BASE_URL%` icons | leave (fixed) | Uses `%BASE_URL%`. |
| T10 | focus scroll shifts after slide | leave (fixed) | Re-scroll at 260 ms. |
| T10 | `.sec` scroll-margin dependency | leave | `theme.css:172` sets it; fine. |
| T11 | StoryCard `aria-hidden` on the visible peek | leave | a11y nicety; single sighted user. |
| T11 | PM footer empty space | leave | Design choice, in REVIEW. |
| T11 | StoryCard `.label:focus` outline none | leave | `:focus-visible` style exists. |
| T11 | `.acts` height +8 px unmeasured | leave | The overlap e2e measures the hit boxes. |
| T11 | overlap e2e coupled to the 10-row fixture | **fix now** | Folded into I8 (fixture data). |
| T12 | highlight index drift when `toLowerCase` changes length | leave | Only exotic Unicode; Korean and English are unaffected. |
| T12 | SavedView empty url `href=""` | leave | M12, cosmetic. |
| T13 | no e2e proving a viewed image is served offline | leave | The SW rule is unit-tested in `sw-routes.test`; check on the device. |
| T13 | publish.spec `afterAll` throws if `beforeAll` failed midway | **fix now** | Cheap, and I8 rewrites this spec anyway. Use `existsSync` guards. |
| T14 | run log has no per-source skip/error lines | **fix now** | I9; it would have exposed C1. |

---

## Declined to judge

- **Gemini summary faithfulness and Korean quality.** It cannot be observed without a key (R12). The prompt rules ("입력만 근거") are reasonable. The I4 hallucination vector is the one concrete risk I found.
- **Exact Gemini free-tier quotas and the model lifecycle as of 12/2026.** I could not verify them offline. I flagged them as a launch-day check in I2 instead of asserting numbers.
- **TechCrunch og:image returning 403 to server-side requests.**
  - The browser loads them (T14 screenshot), and `Thumb` uses `referrerpolicy="no-referrer"` with an onerror placeholder.
  - The blog.google octet-stream WEBP renders in `<img>`.
  - Not a defect.
- **The "adoption shows a large empty image block".**
  - Not reproduced: `T14-adoption-light.png` shows both images loaded.
  - The grey blocks appear only in the `fullPage` capture, where lazy images below the fold never load.
  - `Thumb` shows a lettered placeholder on error, never an empty box.
  - The two banners are different images from the same D2 event template. This is content, not a code bug.
- **The "써보기" button at about 36 pt.** It is 36 px visible, and the hit area is 44 px through `.go::after { inset:-4px }` (`TryTodayCard.svelte:72-87`). That meets the 44 pt rule; the QA measured the visible box. The look is a design choice.
- **Visual taste items from T14** (hero image height, the chip row clipping the PM chip, emoji title alignment, 2-line title clamp, duplicated title in the PM link card). These are design decisions already routed to REVIEW.md; they are not correctness issues.
- **Scheduled-workflow auto-disable after 60 days of inactivity.** The bot commits daily, which should count as activity. I did not verify this.
- **The public repo exposing the feed.** The spec explicitly accepts it (§3).
- **iOS storage eviction of localStorage and Cache Storage.** Home-screen web apps are exempt from Safari's 7-day eviction, and the app is used daily. Out of scope.
- **The Study tab, web push and the Scriptable widget.** Spec non-goals or §9 later.
- **Search performance on a multi-year `index.json`.** It is a future scale concern, noted only as growth in M6.
- **Spec §7 roles (planner and qa-reviewer agents, board.html).** These are process artifacts, not product behaviour; they were superseded by the SDD rulings R10, R11 and R19.

---

## Recommendations

Suggested fix-wave order. Each step is small and test-first.

1. **C1** (normalize_url query) and **I9** (per-source log lines), together. The log immediately shows whether any other source is collapsing.
2. **C2 deterministic layer** (`is_desktop_only`, the app_update include/exclude filter, word-boundary `is_ai_topical`) plus **C3 deterministic layer** (≥3 shared content tokens). These are pure functions with fixture tests built from the 12-06 and 12-07 titles listed above.
3. **C2/C3 LLM screen in the existing per-section call.** This means over-selecting, adding `keep/reject/dup_of`, trimming in `run()`, and calling `mark_shown` after the trim. It adds no extra calls. Add a test with a fake client that rejects one item and marks another as a duplicate.
4. **I1** (same-day rerun), **I2** (retry, fallback visibility in Telegram), **I3** (sanitize instead of crash), **I4** (og:description before summarize, prompt tweak) and **I5** (`_is_question`).
5. **Web fixes:** **I6** (rank column 24 px) and **I7** (visibilitychange refresh).
6. **I8:** e2e fixture data, a frozen clock, and the publish.spec guards. Then re-run `SHOT_PREFIX=final SHOT_EXTRA=1 npm run shots`, so the user reviews screenshots that pass.
7. **Re-run the T14 dry-run** into `.tmp` and have the qa-reviewer re-check duplicates, topic fit and new_apps platform. Expect 블로터 and AI타임스 back with fresh items.
8. **On launch day,** after the user adds the key: run `workflow_dispatch` once, read the `[summarize]`/`[collect]` lines in the Actions log, and only then delete the demo data (M9) if desired. With I1 fixed, a second dispatch is safe.

Plan-level note: the plan put all topical judgement in keyword filters before the LLM, and gave the LLM only summarization. The spec's section definitions ("유명 앱이 새 기능을 추가한 소식", iPhone plus web only, "같은 소식 묶기") need semantic judgement, which the plan never assigned to any step. That gap, not the implementation, is the main reason the QA failed.

---

## Assessment

**Ready to merge? With fixes.**

The engineering is solid:
- Clean module boundaries, real failure isolation, no secret leaks, and safe rendering.
- A thoughtful offline and caching design.
- 172 passing unit tests.
- Disciplined handling of rulings.

But the product goal is judged on the first real morning feed, and today that feed would be about one-third off-spec:
- Duplicate stories.
- Political and legal items in AI.
- Hardware, deals and industry news in app_update.
- Half of new_apps Mac-only.
- Korean news sources silently reduced to one stale article (C1).

Three of these causes are in selection, so adding the Gemini key does not fix them. C1–C3 must land before the user pushes. I1–I3 and I7 protect launch day itself (a re-run after a key typo, a silent fallback, a single bad title, a resumed PWA showing yesterday). I8 is needed so the screenshots in the user's review pass are trustworthy. None of these require architectural change; the LLM screen reuses the existing per-section call, so the free-tier budget is unchanged.
