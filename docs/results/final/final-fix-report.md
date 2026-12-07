# Final fix report: trend-feed (branch build/v1)

Commit range: `2ab97e0..627154e`. There are 10 local commits and nothing was pushed.

| commit | group |
|---|---|
| 9f0cc4d | dedup (C1, C3) |
| 8914149 | scope filter (C2 rules, M10, M2) |
| e3f642b | LLM gate (C2 LLM layer, I4 prompt, I5) |
| 3c69c5d | robustness (I1, I2, I3, I4 enrich, I9, M1, M6, M8, T8 alerts) |
| 8d87362 | web (I6, I7) |
| 4439d4d | e2e (I8, T11, T13) |
| e20a912 | scope follow-up found during the 12-07 regeneration |
| 7fceb2d | data (12-07 regeneration) |
| 627154e | docs (T14.md, REVIEW.md, STATUS.md, shots) |

## Per-finding table

| ID | Fix | file:line | Covering test |
|---|---|---|---|
| C1 | `normalize_url` keeps non-tracking query params such as `?idxno=`. It drops only utm_/fbclid/gclid/ref/mc_*/cmpid. | pipeline/trendfeed/dedup.py:42 | test_dedup.py `test_dedup_keeps_articles_that_differ_only_by_query_id`, `test_normalize_url_keeps_ids_and_drops_tracking` |
| C2 (rules) | Filter registry `FILTERS` (ai / ai_news / app / app_lite) per source in config.py. new_apps drops dev tools and desktop-only apps. Covers politics and court news, hardware, deals and rumours, and Mac/Windows/computer apps. The rules run in `--dry-run`. | pipeline/trendfeed/collect.py:13, classify.py:60-126, config.py, sources/apps.py | test_scope.py (17 tests: real failing titles plus good titles), test_collect.py `test_collect_applies_named_filters`, `test_collect_drops_desktop_only_and_dev_tool_apps`, `test_real_config_screens_general_feeds` |
| C2 (LLM) | The existing per-section call returns keep/reject/dup_of on over-selected candidates (1.5×). `screen()` validates the answer, and malformed output falls back to the rule result. Rejected items are remembered as shown, and leftovers go back to the pool. No extra calls. | pipeline/trendfeed/summarize.py:284 (`screen`), :306 (`build_section`), select.py:144 (`settle`), prompts/*.txt | test_summarize.py `test_build_section_*` (7), `test_prompts_ask_for_screen_fields_and_section_scope`; test_main.py `test_run_drops_llm_rejected_cards_and_remembers_them` |
| C3 | Same-story merge: within 72h, ≥2 rare title tokens shared. Same-source pairs also need ≥3 shared tokens in title + first sentence. Section-level common words (df > max(4, 3%)) and a stopword list are excluded. | pipeline/trendfeed/dedup.py:87, :106 | test_dedup.py `test_dedup_merges_crypto_story_from_three_outlets`, `test_dedup_merges_yo_relaunch_across_outlets`, `test_dedup_keeps_unrelated_stories_apart`, `test_dedup_does_not_merge_far_apart_dates` |
| I1 | `History.forget_day(today)` runs at start, and chosen items are no longer popped from the pool. The App Store baseline is stored with its date, so a same-day rerun reselects identical cards. | pipeline/trendfeed/history.py:87, :93; main.py:36; select.py | test_main.py `test_rerun_same_day_reselects_same_cards`; test_history.py `test_forget_day_drops_only_todays_marks`, `test_appstore_baseline_survives_same_day_rerun` |
| I2 | Bounded retry: up to 2 retries, 20s backoff, Retry-After capped at 60s, on 429/5xx/timeout only. After a final 429 the client is `exhausted` and later sections fall back at once. `report["fallback_sections"]` feeds the Telegram line "요약 대체 n/m 섹션" and the log summary. The key is sent only in a header and never logged. | pipeline/trendfeed/summarize.py:22, :60; main.py:30; notify.py:33 | test_summarize.py `test_gemini_retries_429_with_retry_after_then_succeeds`, `test_gemini_retries_5xx_and_timeout_with_backoff`, `test_gemini_retry_is_bounded_and_quota_exhaustion_stops_later_calls`, `test_gemini_does_not_retry_client_errors`, `test_fallback_logs_to_stderr_without_secrets`; test_notify.py `test_build_message_reports_fallback_and_failed_sources`, `test_main_passes_run_report_to_message` |
| I3 | `write_feed` drops only the invalid card, with a log line. It removes empty sections and clears an invalid or orphaned try_today. It still raises on structural errors or when every card is gone. `clean_text` unescapes repeatedly and neutralises leftover `<x>`/entities. | pipeline/trendfeed/publish.py:21; models.py:36 | test_publish.py `test_write_feed_drops_only_the_invalid_card`, `test_write_feed_still_raises_on_structural_errors`, `test_write_feed_clears_*` (2), `test_clean_text_reaches_plain_text` |
| I4 | Items with an empty summary get the page's og:description (and image) before summarising. Prompts say "입력 요약이 비어 있으면 1줄, 지어내지 않는다". | pipeline/trendfeed/images.py:52; prompts/*.txt:7 | test_images.py `test_enrich_items_*` (2), `test_find_description_prefers_og_then_meta`; test_main.py `test_run_fills_empty_summary_from_page_description`; test_summarize.py `test_prompts_tell_model_not_to_invent_for_empty_summaries` |
| I5 | `_title` no longer strips "?". A question title from the LLM falls back to the source title with "?" kept. `is_question` covers ?, Korean question endings, an English leading auxiliary verb, and an "or is he" tail. Selection down-ranks questions (`QUESTION_PENALTY`). | pipeline/trendfeed/summarize.py:112; classify.py:136; select.py:16 | test_summarize.py `test_summarize_rejects_question_titles_from_llm`, `test_fallback_keeps_question_mark_instead_of_mangling`; test_scope.py `test_is_question_*`; test_select.py `test_question_titles_rank_below_equal_fact_titles` |
| I6 | Rank column 20→24px with `white-space: nowrap` | web/src/components/RankList.svelte:144 | e2e shots.spec.ts overlap test: `rankH <= 44`. It failed at 88px before the fix and passes after. |
| I7 | `visibilitychange`/`pageshow` handler: when the shown feed isn't today's KST feed, or is the "준비 중" screen, it refreshes. It does not refetch when today is already shown. | web/src/views/TodayView.svelte:66-78 | web/tests/today.test.ts `TodayView resume (I7)` (3 tests, failed first) |
| I8 | e2e has its own data, `web/e2e/fixtures/data`, copied over `dist/data` by `e2e/use-fixture.mjs` in the webServer command. Every spec sets the clock with `page.clock.setFixedTime` (`atKst`). Dates come from the fixture: the banner case uses the next day, and publish uses the next day at 05:30. No real ids are used. | web/playwright.config.ts:28; web/e2e/helpers.ts:24; offline/publish/shots specs | the whole e2e suite: 38 passed, 1 skipped |
| I9 | Per-source `[collect] <name>: <n> items, kept <k>` or `FAIL <Class HTTP status>` lines; a `[dedup]` count line; `[images] filled x/y`; `출처 실패 k (names)` in the summary and Telegram | pipeline/trendfeed/collect.py:53; http.py:7; images.py:72/94; main.py | test_collect.py `test_collect_reports_each_source`, `test_fetch_feed_records_http_status`; test_images.py `test_fill_images_logs_counts`; test_main.py `test_run_reports_sources_and_fallbacks` |
| T3 / M10 | `is_ai_topical` uses word boundaries for English and substrings only for Korean terms | pipeline/trendfeed/classify.py:15-40 | test_scope.py `test_is_ai_topical_ignores_substrings`; test_rss.py `test_is_ai_topical_hyphen_plural_punct` |
| T5 | Same as C1 | — | — |
| T6 | Same as I2 | — | — |
| T7 | `fill_images` logs filled/attempted | pipeline/trendfeed/images.py:94 | test_images.py `test_fill_images_logs_counts` |
| T8 | "실패 알림" steps: update-data (`failure() && steps.gen.outcome != 'failure'`) and deploy (`failure()`). Secrets are passed through env and curl output is discarded. The commit step also runs `git pull --rebase`. | .github/workflows/daily.yml:45, :77 | test_notify.py `test_workflow_alerts_on_failures_before_main_and_rebases_before_push` |
| T11 | The overlap e2e runs on fixture data (10 new_apps) | web/e2e/fixtures/data/2026-12-06.json | shots.spec.ts overlap test |
| T13 | publish.spec `afterAll` restores only backups that exist (`existsSync`) | web/e2e/publish.spec.ts:26 | publish project run |
| T14 | Same as I9 | — | — |
| M1 (optional) | Freshness uses the real `now` on the live date | pipeline/trendfeed/main.py | test_main.py `test_run_scores_freshness_from_real_now_on_the_live_date` |
| M2 (optional) | Naive pubDates from KST sources get +09:00 | pipeline/trendfeed/sources/rss.py:13 | test_rss.py `test_naive_dates_use_source_timezone`, `test_real_config_marks_kst_sources` |
| M6 (optional) | Pool summary capped at 300 chars; compact history JSON | select.py, history.py | test_select.py `test_pool_entries_keep_summary_short`; test_history.py `test_history_saves_compact_and_keeps_appstore_baseline` |
| M8 (optional) | try_today offers only new_apps, plus app_update cards whose link is apps.apple.com or play.google.com | pipeline/trendfeed/summarize.py:351 | test_summarize.py `test_pick_try_today_offers_only_apps_not_news_articles` |
| (follow-up) | The 'ai' title filter also drops politics and court stories. Added 법원/판결, plus "computers"/"pc" as desktop markers. | classify.py:52, :113; collect.py:14 | test_scope.py `test_title_filtered_ai_sources_also_drop_court_stories`, `test_desktop_only_catches_computer_transfer_tools` |

## Not done, with reasons

- **Declined-to-judge items** (the adoption empty grey block and the 써보기 ~36pt size) were not touched, as instructed.
- **M3** (cron minute): recorded in REVIEW, because it changes the user-visible schedule.
- **M4**: partly done (rebase before push, failure alerts). The rest was left out because it is beyond scope.
- **M5** (code pushes don't redeploy): not touched, because it needs a workflow design choice.
- **M7** (`purgeOnQuotaError`): skipped. The SW config file was not otherwise touched, and the cost is low.
- **M9** (demo feeds): e2e no longer depends on them. Deleting them is noted in REVIEW for the user to decide.
- **M11**: recorded in REVIEW.
- **M12**: skipped, because SavedView was not otherwise touched.
- **Gemini `thinkingBudget`**: not added, because support differs across models. Noted in REVIEW.
- **Real-Gemini verification** of the LLM gate is still pending. There is no key locally. The LLM path is covered only by fake-client tests.

## Feed numbers, 2026-12-07 (dry run, rules only)

| Metric | Before | After |
|---|---|---|
| per section | ai 8 / app_update 6 / new_apps 10 / adoption 2 / pm 3 = 29 | ai 8 / app_update 6 / new_apps 10 / adoption 2 / pm 3 = 29 |
| same-story duplicates | 2 stories (Huang ×3, Yo ×2) | 0 |
| off-topic, ai | 3 | 0 (borderline 1: Decoder podcast `84099a80f39a`) |
| off-topic, app_update | 2 + 1 app showcase | 0 clear (borderline 2: `38bf12122a5b` HomeView widgets, `a489527f5b65` shopping-app price column) |
| Mac/desktop-only new_apps | 5 | 0 |
| question titles | 1 + 1 quasi | 0 |
| empty summaries | 2 | 0 |
| images (non-new_apps) | 19/19 | 17/19 (2 GeekNews pages have no og:image) |
| backfill cards | 0 | 0 |

- **Short sections:** none on 12-07. After the rule filters there are 18 new_apps candidates and 4 adoption candidates. When a section is short, the existing rule applies: backfill from the 14-day pool, then hide the section. new_apps shows fewer than 10 when there are not enough.
- **Idempotency:** a third same-day run produced identical ids for all 30 cards, try_today included.
- **First rerun:** the App Store request hit `ReadTimeout`. It surfaced as `출처 실패 1 (App Store)` in the log and summary. The next run succeeded.

## Commands and outputs

```
$ cd pipeline && python -m trendfeed.main --dry-run --date 2026-12-07 --out ../web/public/data --state ../.tmp/history.json
[collect] OpenAI: 1447 items, kept 1447
... (one line per source)
[collect] 바이라인네트워크: 20 items, kept 0
[collect] App Store: 50 ranked
[dedup] ai 102, app_update 64, new_apps 18, adoption 4, pm 39
[images] described 1/1 empty summaries
[images] filled 13/25
2026-12-07: ai 8, app_update 6, new_apps 10, adoption 2, pm 3 / try_today 있음 / 요약 대체 0/0 섹션 / 출처 실패 0

$ cd pipeline && python -m pytest -q          -> 256 passed
$ python -m pytest tools -q                   -> 4 passed
$ cd web && npm test                          -> Test Files 10 passed, Tests 86 passed
$ npm run build                               -> ok (dist/sw.js generated)
$ npx svelte-check                            -> 430 FILES 0 ERRORS 0 WARNINGS
$ SHOT_PREFIX=T14 SHOT_EXTRA=1 npx playwright test   -> 38 passed, 1 skipped (dark skeleton is light-only by design)
```

Shots:
- e2e fixture: `docs/results/shots/T14-*.png`
- regenerated live 12-07 data: `T14-final-{today,app_update,new_apps}-{light,dark}.png`

I viewed today and new_apps: the date is 12/7, the rank column fits on one line, and there are no Mac apps.

## Concerns

- The rule keyword lists are tuned on two days of real titles. They will need trimming if good items start to disappear (listed in REVIEW).
- `.tmp/history.json` holds a legacy `appstore_prev_ids` with no date from an earlier run. The baseline therefore matched today's ranking, so App Store "new entries" were few this time. This is self-healing from the next date.
- `web/e2e/fixtures/data/2026-12-06.json` is a copy of the demo feed. If the schema changes, regenerate it.
- Backups from before this wave: `.tmp/history.before-final.json` and `.tmp/2026-12-07.before-final.json`. They are not committed.
