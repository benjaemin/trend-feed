# Final re-review: fix wave 2ab97e0..627154e

Reviewer: re-review (read-only). I did it myself in passes: pipeline source (classify, collect, dedup, history, select, summarize, publish, models, images, main, notify), prompts, workflow, web (RankList, TodayView, tests), e2e (helpers, specs, config, fixtures), and the 12-07 data file.

Evidence I gathered myself: read the 12-07 feed with a script (no duplicate ids or urls, no Mac-only new_apps, no question titles; 8/6/10/2/3 cards). Probed `clean_text`, `is_question`, `is_ai_news`, `is_app_news` and `is_desktop_only` with a few ad-hoc titles. I did not re-run any suite and did not run e2e. The test counts (256/4/86, e2e 38+1) are the implementer's claims; I checked that the covering tests named in the report exist in the diff and assert the stated behaviour, but I did not see their output run. Line numbers below are positions in `review-2ab97e0..627154e.diff` ("diff:N") plus the function name.

---

### Finding Verdicts

| ID | Verdict | Where | Notes |
|---|---|---|---|
| C1 | ADDRESSED | dedup.py `normalize_url` (diff:1885-1893) | Keeps non-tracking query params, so `?idxno=` stays distinct. Tests `test_dedup_keeps_articles_that_differ_only_by_query_id`, `test_normalize_url_keeps_ids_and_drops_tracking`. The 12-07 feed now has AI타임스 (2 cards) and 블로터 (2 cards). |
| C2 | ADDRESSED (rules verified; LLM layer verified only with fakes) | classify.py (diff:1526-1706), collect.py `FILTERS` / `_new_app_ok` (diff:1724-1735), config.py filters, summarize.py `screen` / `build_section` (diff:3235-3288), prompts/*.txt | See "Scope and over-filtering" below. 12-07 new_apps has 0 Mac-only items; ai has no politics or legal items. app_update still has about 3 borderline cards (Fortnite, 모빌대리 launch, 쇼핑앱 column). That is what the LLM screen is for. It cannot be exercised without a key, so launch day is the first real test. |
| C3 | ADDRESSED | dedup.py `same_story` / `dedup` (diff:1931-1998) | Rare-token overlap within 72 h, with a stricter rule for same-source pairs. Tests use the real crypto and Yo titles, plus keep-apart and far-apart-date cases. The 12-07 feed has no duplicate stories. |
| I1 | ADDRESSED | history.py `forget_day`, `appstore_baseline`, `set_appstore` (diff:2048-2063); main.py (diff:2254, 2264-2267); select.py (chosen items no longer popped from pool, diff:2816-2819) | I traced it. `forget_day` clears only today's shown/apps. The App Store baseline is stored with its date, so a rerun reuses the day-1 baseline. Leftovers go to the pool, and rejected items are marked shown for the day. `test_rerun_same_day_reselects_same_cards` compares ids across two runs, including pool-only pm backfill and the saved baseline. Next-day no-repeat is also asserted. |
| I2 | ADDRESSED | summarize.py `GeminiClient.generate_json` (diff:3098-3142), `build_section` `fell_back`; notify.py `build_message`; main.py (diff:2291, 2336-2341) | Retry is bounded (2 retries; 429, 5xx, timeout and connection errors only). Timeout is raised to 120 s. After a final 429 the client is `exhausted`, so later sections fall back at once. Logs carry only the class and HTTP status. The key stays in the header (`test_gemini_*` use "SECRET" and assert it is absent from the logs and URL). Telegram shows "요약 대체 n/m 섹션". See minor note M-b on partial responses. |
| I3 | ADDRESSED | models.py `clean_text` (diff:2362-2394); publish.py `_drop_invalid_cards` / `write_feed` (diff:2641-2684) | `<think>` becomes `‹think›`, and `AT&amp;amp;T` becomes `AT&T`. A single invalid card is dropped with a log line. It still raises on structural errors or when every card fails. try_today is cleared if it is invalid or orphaned. Tests exist for each. A cosmetic regression is listed under New Breakage (M-c). |
| I4 | ADDRESSED | images.py `enrich_items` / `find_description` (diff:2136-2173); main.py (diff:2287); prompts | Runs before summarising and reuses the same page fetch for the image. The prompts no longer force 3 lines when the input is empty. The 12-07 data has no empty summaries (per the report; I saw no empty cards). |
| I5 | ADDRESSED | summarize.py `_title` (diff:3156-3166); classify.py `is_question`; select.py `QUESTION_PENALTY` | `?` is no longer stripped, and an LLM question title falls back to the source title. Question titles are down-ranked in selection. This follows the original finding's own recommendation. On the fallback path a question source title can still be published, with only a 1-point penalty. See M-d. |
| I6 | ADDRESSED | RankList.svelte (diff:5399-5417) | 24px column plus `white-space: nowrap`. The overlap e2e asserts `rankH <= 44` (shots.spec diff:4384-4398), run on the fixture's 10-row new_apps. The report says it failed at 88px before the fix. |
| I7 | ADDRESSED | TodayView.svelte (diff:5443-5457); tests/today.test.ts (diff:5485-5557) | `visibilitychange` and `pageshow` refresh only when the feed shown is not today's KST feed, or when the "준비 중" screen is showing. Only in today mode. Three tests cover the new KST day, the "준비 중" case and the no-refetch case. |
| I8 | ADDRESSED | web/e2e/fixtures/data/*, e2e/use-fixture.mjs, playwright.config.ts (diff:4463-4470), helpers.ts, specs | Fixture data is copied over `dist/data` in the webServer command. The clock is fixed with `page.clock.setFixedTime`. No hard-coded real dates remain (`nextDay(LATEST)` is used). Real behaviour is still exercised; see "e2e" below. |
| I9 | ADDRESSED | collect.py (diff:1740-1779), http.py `describe_error`, images.py logs, main.py summary and Telegram | Per-source `[collect] name: n items, kept k` or `FAIL Class HTTP s`, `[dedup]` counts, `[images] filled x/y`, and "출처 실패 n" in the run summary and Telegram. Tests are named in the report and exist (`test_collect_reports_each_source`, `test_fetch_feed_records_http_status`, `test_fill_images_logs_counts`, `test_run_reports_sources_and_fallbacks`). |

Deferred minors marked "fix now" in the triage table:

| Item | Verdict | Where |
|---|---|---|
| T3 classify substring false positives (M10) | ADDRESSED | classify.py `_AI_EN` word-boundary regex; `test_is_ai_topical_ignores_substrings` and `..._keeps_real_ai_titles` pin both sides |
| T5 dedup drops query ids | ADDRESSED | same as C1 |
| T6 no 429 retry | ADDRESSED | same as I2 |
| T7 fill_images not counted or logged | ADDRESSED | images.py `fill_images` (diff:2194-2212) |
| T8 no failure alert for pre-main steps | ADDRESSED | daily.yml (diff:131-139, 161-168): `failure() && steps.gen.outcome != 'failure'` on update-data and `failure()` on deploy. Secrets come in through `env:` and curl output goes to /dev/null. `test_workflow_alerts_on_failures_before_main_and_rebases_before_push` exists. |
| T11 overlap e2e coupled to the 10-row fixture | ADDRESSED | fixture has 10 new_apps (I confirmed the section counts 8/6/10/2/3 in the fixture file) |
| T13 publish.spec `afterAll` guards | ADDRESSED | publish.spec.ts (diff:4252-4263) `existsSync` guard |
| T14 run log lacks per-source lines | ADDRESSED | same as I9 |

Optional minors the implementer also did (M1, M2, M6, M8) look correct. M1 uses real `now` only when the run date equals the live KST date. M2 applies +09:00 to naive dates only. M6 is compact history JSON plus a 300-char pool summary. M8 offers try_today only new_apps or app_update cards whose URL is an App Store or Play Store link.

Scope and over-filtering (the item you asked me to focus on):

- Reject and keep cases are both pinned in `test_scope.py`: `OFF_TOPIC_AI` against `GOOD_AI`, `NOT_APP_FEATURE` against `APP_FEATURE`, `DESKTOP_ONLY` against `PHONE_OR_WEB`. That includes "Sync Notes ... Mac, iPhone and the web", a Mac-mentioning app that is kept.
- `is_desktop_only` checks the mobile and web markers after the desktop markers, so an iPhone or web app whose text also says Mac is kept. I confirmed with a probe: "Track habits on iPhone and Mac" is kept.
- The filters are recall-lossy. My probes showed these legitimate-looking titles being dropped (Minor, see M-a):
  - "Anthropic adds election-info safeguards to Claude" (the "election" term in the AI off-topic list).
  - "Google Photos can now remove objects" (no app word in the strict include list).
  - "WhatsApp adds feature to report spam" ("report" in the exclude list).
- The strict `app` filter applies to the Verge, 9to5Mac, 블로터 and 바이라인네트워크 only. The pool holds only already-filtered items, so a slow day can leave app_update short of 5. The existing rule hides a short section only after pool backfill. The report itself lists tuning as a known concern.

The LLM gate:

- `screen()` falls back to the rule result when fewer than half of the items come back, or when 3 or more items are all dropped. Out-of-range or non-int `dup_of`, an unknown reject reason and `keep` of a non-bool are ignored or mapped to "other". `test_build_section_malformed_screen_uses_rule_result(bad)` is parametrised over malformed inputs, and `test_build_section_ignores_out_of_range_dup_and_unknown_reason` covers the rest.
- The number of calls is unchanged: one call per section through `build_section`. The only added calls are the bounded 429/5xx retries.
- Gap (Minor, M-b): a plausible-looking but too-aggressive answer, for example 7 of 9 rejected, passes `screen()`. There is no refill from the pool after the screen. The section falls below its minimum, and the rejected items are marked shown. This is the design the original review proposed, but the spec's refill rule is then not honoured on those days.

e2e and `page.clock`:

- `page.clock.setFixedTime` fixes only `Date`; timers keep running. That is why the 3 s NetworkFirst timeout and the pull-to-refresh and skeleton delays are unaffected. The service worker runs in its own context with the real clock, so the SW caching logic is not altered.
- The offline test still goes online, warms the SW, then goes offline and reloads. It now asserts the "최근 피드" banner under a next-day clock. A new test asserts the banner is absent when the clock matches the latest fixture date, so both branches are exercised.
- The publish flow still mutates `dist/data` and checks the title changes, offline and online, which exercises the real SW and cache path.
- One limitation: because the e2e runs on a fixture copy of the old demo feed, it no longer detects regressions against live-data shape. That is the intended trade-off.

---

### New Breakage in the Fix Diff

**Critical:** none.

**Important:** none.

**Minor:**

- M-a. Over-filtering in the rule lists (classify.py `_OFF_AI_EN` "election", `_APP_IN_EN` list, `_APP_OUT_EN` "report", "cases?", "best"; diff:1606-1656). See the probe results above. The tests pin the known good and bad titles only. Worth a pass after the first week of real feeds. The report already flags the lists as temporary.
- M-b. LLM screen has no floor and no refill (summarize.py `build_section`, diff:3257-3288). It also reports `fell_back` only when the whole response is empty. A partial response (more than half but not all items) leaves some cards in English without being counted in "요약 대체". Suggest a minimum-keep guard (for example, ignore the screen when it would leave fewer than `lo` cards) or count partial responses.
- M-c. `clean_text` now strips only a whitelist of HTML tags (models.py `_HTML_TAGS`, diff:2362-2370). Unlisted tags from real feeds, such as `<o:p>` and `<amp-img>`, are now shown as `‹o:p›` rather than removed. My probe confirms it. Cosmetic, but it is a regression from the old catch-all strip, and it also turns the prose "a < b and c > d" into `‹ b and c ›`. Consider adding common unknown-tag shapes (`o:p`, `amp-*`) to the pattern.
- M-d. `is_question` English-start rule flags fact titles beginning with a name such as "Do Kwon ..." or "Will Smith ..." (classify.py `_Q_EN_START`, diff:1693). Effect is a 1-point down-rank, and on the LLM path the title falls back to the original, which is the same text. Harmless but noisy.
- M-e. Worst-case runtime with persistent timeouts: 3 attempts of 120 s plus 20/40 s of backoff per section, across 7 calls. That is about 50 minutes. Timeouts do not set `exhausted`. The job default timeout is 6 h, so it does not fail, but it delays the 06:00 feed. Consider `timeout-minutes` on the job.
- M-f. daily.yml: the curl command lines in both alert steps have the `\` continuation collapsed into one long line with runs of spaces (diff:139, 168). It works, but it is ugly and will confuse the next editor.

---

### Out-of-Scope Observations

- The 12-07 feed contains a "How to train your robot..." podcast card in ai, a Mac menu-bar app card ("HTML Review Bridge") in ai, and the three borderline app_update cards listed above. The implementer recorded these as borderline. They are not caused by the fix.
- M3, M4 (partly), M5, M7, M9, M12 and the Gemini `thinkingBudget` were deliberately not done, with reasons in the report. None was a "fix now" item.
- Gemini model name and quota are still unverified. The LLM gate, retries and screen are covered only with fake clients. Launch day will be the first real call; read the `[summarize]` and `[gemini]` lines in the Actions log.
- The 12-06 and 12-07 demo feeds still ship in `web/public/data` (M9). e2e no longer depends on them.

---

### Verdict

**Fix wave approved.** All of C1, C2, C3, I1 through I9 and the eight "fix now" deferred minors are ADDRESSED. That is 20 of 20 ADDRESSED, 0 PARTIALLY, 0 NOT ADDRESSED. I found no new Critical or Important breakage, and 6 Minor items (M-a to M-f), none of which blocks. The 12-07 data file has no duplicate stories, no Mac-only new_apps and no question titles.

Caveats: the LLM keep/reject/dup layer and the retry logic are verified only by fake-client tests and by reading the code. The rule lists are tuned on two days of titles and will need adjusting. I did not re-run the suites; the test counts are the implementer's claims, supported by the named tests existing in the diff.
