# Test plan: Vikunja v2.8.0

**Goal:** find out whether a small team can safely use this version, and report real bugs clearly.

**Expected results come from:** the API description shipped with the app, the Vikunja documentation, and its security policy (trust model). If none of them says what should happen, we write a question, not a bug.

## What we test first

Score = chance x damage, each from 1 (low) to 3 (high). These are our first estimates; we change them as results come in.

| Risk | Chance | Damage | Score | Phase |
|---|---|---|---|---|
| Someone sees or changes another user's tasks | 2 | 3 | 6 | 2, 5 |
| A read-only member gains more rights (users, teams, link shares) | 2 | 3 | 6 | 2, 5 |
| A task is lost, or a change is not saved | 2 | 3 | 6 | 2, 3 |
| Dates, time zones, reminders and repeating tasks are wrong | 3 | 2 | 6 | 2, 3 |
| Errors when several requests arrive together (SQLite) | 3 | 2 | 6 | 2, 4 |
| Login, password or API token rules fail | 1 | 3 | 3 | 2, 5 |
| Filters and search give wrong results | 2 | 2 | 4 | 2, 3 |
| Moving cards on the board fails | 2 | 2 | 4 | 3 |
| Uploaded files: wrong size limit or wrong access | 1 | 3 | 3 | 2, 5 |
| The website is hard to use with a keyboard or screen reader | 2 | 2 | 4 | 5 |
| The app is slow with many users | 2 | 2 | 4 | 4 |

## Phases

| Phase | Work | Finished when |
|---|---|---|
| 1 | App, plan, smoke tests | Smoke tests pass and the first manual session is done |
| 2 | API tests | Every risk marked phase 2 has tests |
| 3 | Website tests in 3 browser engines | Main user journeys run in all three |
| 4 | Load tests | Response times and error rates measured |
| 5 | Accessibility and security checks | Results reviewed by hand |
| 6 | GitHub Actions | Tests run on every push |
| 7 | Quality dashboard | Built only from saved results |
| 8 | AI-suggested tests | Suggestions scored against our own tests |

## Rules

- **Start:** the app file matches the official SHA-256 (`docs/app_under_test.md`) and the smoke tests pass.
- **Stop:** all planned tests ran, and every failure is a bug, a known issue, a question or a test mistake.
- **Pause:** the smoke tests fail.
- **Safety:** only our own copy on 127.0.0.1, with fake users.
- **Bug reports:** reproduce on a fresh database, check `known_issues.md`, search the site, and get the project owner's OK before sending. Security problems go privately to the authors.
- **Not tested:** mobile and desktop apps, paid features, real email, PostgreSQL and MySQL, imports from other products, outside login services.
- **Real login limit:** our test copy raises it; it is tested with the real limit in phase 5 (`test_login_limit.py`).
- **Limit:** we run on Windows with SQLite; results may differ elsewhere.

## Progress

**Phase 2 done on 2026-12-04:** 214 API tests. Two full runs in a row: 204 passed, 10 expected failures (each one is in `findings.md`).

| Phase 2 risk | Tests |
|---|---|
| Someone sees or changes another user's tasks | `test_permissions.py`, `test_search.py`, `test_attachments.py` |
| A read-only member gains more rights | `test_permissions.py` (120 cases), `test_attachments.py` |
| A task is lost, or a change is not saved | `test_tasks.py` (merge-patch, trash, parallel writes) |
| Dates, reminders and repeating tasks | `test_tasks.py` |
| Errors with parallel requests (SQLite) | `test_tasks.py` |
| Login, password or API token rules | `test_auth.py` |
| Filters and search | `test_search.py` |
| Uploaded files: size limit and access | `test_attachments.py` |

**Phase 7 done on 2026-12-08:** `dashboard/build.py` turns the saved results (results/runs, results/load, findings.md) into one file, `dashboard/index.html`: stat tiles, results per area, saved runs, three load charts, the findings, a table under every chart, and dark mode. Last full run: 313 passed, 32 expected failures, 37 skipped on purpose, 0 failed (with the set-up retry for K2).

**Phase 8 done on 2026-12-08:** a separate AI agent, given only the API description and the public docs, suggested 40 test ideas. 18 were already covered, 11 became tests in `test_ai_suggested.py`, 11 are listed for later, and none had a wrong expected result. One new finding (F8: the help page and the app disagree about a filter default). Details and lessons in [ai_suggested_tests.md](ai_suggested_tests.md).

**Phase 6 ready on 2026-12-08, not yet run:** `.github/workflows/tests.yml` runs on every push, on pull requests and by hand.
- Job 1: downloads the official Linux build of Vikunja v2.8.0, checks its SHA-256 (`ci/start_app.sh`), starts it with an empty database, installs the three browser engines, runs the whole suite and keeps the JUnit result and the app log for 30 days.
- Job 2: starts Vikunja with its real login limit and runs `test_login_limit.py`.
- **Not finished:** the repository is private, and GitHub refuses to start runs in every private repository of the account ("startup failure", also in two older repositories). Most likely an Actions billing or minutes setting on the account; the project owner is checking. Phase 6 is done when one run is green.

Set-up requests now try again after a 500 (up to 3 times, with a warning), because the known SQLite issue #4512 (K2) began to stop whole groups of tests at set-up. Requests inside a test are never tried again.

**Phase 5 done on 2026-12-07:** accessibility and security, every automatic result checked by hand. Details in [accessibility.md](accessibility.md) and [security.md](security.md).

| Risk | Result |
|---|---|
| The website is hard to use with a keyboard or screen reader | Usable with the keyboard alone; 6 small problems (A1 to A6), none blocks a task |
| Login, password or API token rules fail | Forged login keys refused; the real login limit (10 per minute) works and cannot be escaped with faked address headers |
| Someone sees or changes another user's tasks | Stored web code (XSS) never ran in 6 pages and 3 engines; other websites cannot read the API |
| (new) Website protection headers | Missing (S1, question): another site can show Vikunja in a frame |

Full run on 2026-12-07: 300 passed, 29 expected failures, 37 skipped on purpose (axe only in Chromium, the skip link not in WebKit, the frame test only in Chromium), 1 set-up error from known issue #4512 (K2); the file with that error passed when run again.

New tests: `test_accessibility.py` (axe on 12 pages in Chromium, keyboard and 320 px in 3 engines), `test_security.py`, and `test_login_limit.py`, which runs only with `start_app.ps1 -RealLimits` and `pytest -m login_limit`. The "still to test: real login limit" rule above is now done.

**Phase 4 done on 2026-12-07:** load tests with k6, two full runs, details and limits in [load.md](load.md).

| Risk | Result |
|---|---|
| The app is slow with many users | No: with 100 people working at once, 95% of answers under 30 ms |
| Errors when several requests arrive together (SQLite) | Yes, from 25 people: some saves fail with "database is locked" (F3), nothing lost or doubled |

New finding from the load test: F7 (a change that changes nothing gets 304). API tests now 216: 204 pass, 12 expected failures.

**Phase 3 done on 2026-12-07:** 14 website tests in `test_web.py`, each run in Chromium, Firefox and WebKit (42 runs). Two full runs in a row (API and website): 243 passed, 13 expected failures (the 10 from phase 2, plus F1 once in each engine).

| Journey | Test |
|---|---|
| Log in with the form, log out; wrong password | `test_login_form_and_logout`, `test_wrong_password_is_refused_with_a_message` |
| Create a project and 3 tasks, reload | `test_create_project_and_tasks_keeps_them_after_reload` |
| Blank title refused | `test_blank_task_title_cannot_be_added` |
| Due date from the date picker | `test_due_date_from_picker_is_saved` |
| Mark a task done | `test_mark_done_from_task_page` |
| Move a card on the board, reload | `test_kanban_drag_to_doing_is_saved` |
| Search in capitals or part of the name | `test_search_bar_finds_task_whatever_the_case` (3 cases) |
| Delete a task, restore it from Trash | `test_deleted_task_goes_to_trash_and_can_be_restored` |
| Read-only member sees no edit buttons | `test_read_only_member_sees_no_edit_buttons` |
| Web code in a title is shown as text | `test_title_with_web_code_is_shown_as_text` |
| Two tabs (F1) | `test_change_in_second_tab_keeps_change_from_first_tab` (expected failure) |

Each website test makes its own fake user through the API, then checks the result on the page **and** through the API. Window 1400 x 950, English, time zone UTC, in all three engines. WebKit is the engine of Safari, but it is not Safari itself: we have no Mac.

What we learned while writing them:
- In API v2, the board's tasks come back without their column (`bucket_id` 0), so the board test reads the columns from API v1. Close to known issues #4505 and #4513; not a new finding.
- The website saves a new title without the "saved" message it shows for other changes. Not a bug, but tests cannot wait for that message.
- One test mistake was caught: the two-tabs test first failed for a wrong reason (our title step did not work), which an "expected failure" mark would have hidden. We now check the reason with `--runxfail` before marking a test.
