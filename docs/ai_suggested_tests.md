# Phase 8: test ideas from a second AI, compared with ours

**Question:** if a tester asked an AI for test ideas, how many would be useful, and what would it miss?

**How it was done (2026-12-08):**
- A separate Claude agent got only Vikunja's public API description (OpenAPI, v2.8.0) and the public pages on vikunja.io plus the security policy. It was told not to open this project, not to look at GitHub issues, and not to contact the app.
- It returned 40 ideas, highest risk first, each with steps, an expected result and the source of that expected result: [results/ai/suggestions.json](../results/ai/suggestions.json).
- I scored each idea against our existing tests: [results/ai/scoring.json](../results/ai/scoring.json).
- The useful new ideas became tests in [tests/test_ai_suggested.py](../tests/test_ai_suggested.py) (12 passed, 1 expected failure in 3 browser engines). As with the main suite, the expected results come from the API description or the help pages, quoted in each test.

This whole project is AI-assisted. This phase compares two AI sessions: the one that wrote the suite, which also ran the app and read issues, and one that only read the documentation.

## Result

| | Ideas | of them high risk |
|---|---|---|
| Already covered by our tests | 18 | 14 |
| New, now a test | 11 | 7 |
| New, not automated yet | 11 | 3 |
| Wrong expected result | 0 | |

- **Useful:** 22 of 40 ideas were new. 11 of them were quick to turn into tests, because the API description states the expected result clearly (for example "if write is missing on even one, the whole request is rejected").
- **It found one new problem: F8.** The help page says "Include Tasks which don't have a value set" is on by default; the API reference says `filter_include_nulls` defaults to false, and the website starts with the box unchecked. The AI saw that the two pages disagree; the test checked the app.
- **No wrong expected results**, as far as checked: every expected status code it gave for the new tests (412, 403, 422) was the one the app sent. It marked 5 ideas as questions instead of guessing.
- **Not all of its precision was useful.** Some expected results were exact error numbers (13001, 4012) that our tests do not need.

## What the AI missed

Of the 17 findings our own tests produced (see [findings.md](findings.md)), the AI's ideas would have reached about 2:
- **F1** (the second tab overwrites the first) appears as S21, as an open question.
- **F3** (parallel writes on SQLite) also falls under S21.
- **A1 to A6** would only show up if someone ran the scan suggested in S39, which the AI listed with "WCAG level: question".

It missed the findings that came from **looking at real answers** rather than reading:
- F5: `%` and `_` act as wildcards in search.
- F6: the "0 bytes" size message.
- F7: a 304 answer to an unchanged value.
- K2: SQLite locking on single requests.
- A6: sideways scrolling at 320 px in Firefox only.
- S1: missing protective headers.
- F2: link shares with the admin level.

The idea list was a good **checklist of documented promises**. Our tests found the problems that come from using the app.

## Lessons for using AI in test design

1. Give it the specification, and ask for the source of every expected result. That made all 40 ideas checkable, and "no source, so it's a question" kept it from guessing.
2. Run the new tests before believing them. Two of my first versions crashed, because the app sets the refresh cookie twice (for /api/v1 and /api/v2). In another, WebKit showed the website in French and the English button name was not found. Running the tests showed all three.
3. It does not replace exploring the app. Most of our findings (F2, F5, F6, F7, K2, S1, A6) came from real answers that no document describes.

## All 40 ideas

| Idea | Title | Risk | Result | Where / why |
|---|---|---|---|---|
| S01 | Read-only share cannot write via any task endpoint | high | covered | test_permissions.py (read-only actors x every write action) |
| S02 | Unshared user cannot read another user's project, tasks or attachments by ID | high | covered | test_permissions.py, test_smoke.py, test_attachments.py (attachment through another task) |
| S03 | Write-share user cannot escalate to admin actions | high | covered | test_permissions.py (write actors x admin actions); moving a project and creating views not checked |
| S04 | Revoking a user share / removing a team member cuts access immediately | high | new, now a test | test_ai_suggested.py: user share and team membership removed |
| S05 | Link share (read-only) token cannot write and is project-scoped | high | covered | test_permissions.py (link share actors), test_auth.py (link share cannot see sessions or make tokens) |
| S06 | Deleting a link share revokes already-issued link-share JWTs | high | new, now a test | test_ai_suggested.py |
| S07 | Password-protected link share requires correct password | high | new, now a test | test_ai_suggested.py (412 without password, 403 wrong password, password never read back) |
| S08 | Password change invalidates all existing sessions and refresh tokens | high | covered | test_auth.py password_change_ends_old_sessions_and_old_password |
| S09 | Refresh token rotation: old refresh token rejected after use | high | new, now a test | test_ai_suggested.py |
| S10 | Logout and session delete actually end the session server-side | high | new, now a test | test_ai_suggested.py |
| S11 | TOTP enforced at login and wrong codes throttled | high | new, not automated yet | two-step login (TOTP): needs a code generator in the tests |
| S12 | API token scoped permissions are enforced and token expiry honoured | high | covered | test_auth.py token tests (scope, shown once, expiry, delete) |
| S13 | Stored XSS via task title, description, comment, project description | high | covered | test_security.py stored XSS, 6 pages x 3 engines; e-mails not checked (no mail server) |
| S14 | Webhook SSRF to loopback/private addresses refused | high | new, not automated yet | webhooks to internal addresses: worth adding next, high risk |
| S15 | Attachment over files.maxsize rejected per file, others kept | high | covered | test_attachments.py (and found F6: the message says '0 bytes') |
| S16 | Attachment filename path traversal and Windows-reserved names | high | covered | test_attachments.py folder parts removed; Windows reserved names (CON, NUL) not checked |
| S17 | Deleted task goes to trash and restores with its data | high | covered | test_tasks.py, test_web.py trash and restore |
| S18 | Project trash: sub-projects restored, separately trashed tasks stay in trash | high | covered | test_tasks.py project restore; sub-projects not checked |
| S19 | Empty trash with include_others removes others' deletions only where caller is admin | high | new, now a test | test_ai_suggested.py |
| S20 | Full PUT round-trip with Markdown loses no formatting | medium | new, not automated yet | Markdown round trip: low risk for this team |
| S21 | Concurrent edits to the same task: lost update | high | covered | test_web.py two tabs (finding F1) and test_tasks.py parallel writes (F3) |
| S22 | Bulk create is atomic | medium | new, now a test | test_ai_suggested.py (bad item, 101 items) |
| S23 | Bulk update rejected entirely if one task lacks write access | high | new, now a test | test_ai_suggested.py, with a control request |
| S24 | Repeating task (default mode) shifts dates and reminders when done | high | covered | test_tasks.py repeat tests |
| S25 | Monthly repeat on 31 January moves to end of February | medium | covered | test_tasks.py monthly repeat on 31 January |
| S26 | Repeat 'from completion date' counts from done time | medium | covered | test_tasks.py repeat from completion date |
| S27 | Repeating task dropped into kanban done bucket is reopened | medium | new, now a test | test_ai_suggested.py |
| S28 | Relative reminder without base date does not fire; fires in user timezone | high | new, not automated yet | reminders firing at the right local time: needs waiting for a notification |
| S29 | DST boundary for daily repeat and reminders | medium | new, not automated yet | question in the docs (daylight saving change) |
| S30 | Relative date filter respects filter_timezone | medium | new, not automated yet | filter_timezone: worth adding |
| S31 | filter_include_nulls default differs between API and UI | medium | new, now a test | test_ai_suggested.py, xfail: finding F8 (help page and app disagree) |
| S32 | Search and filters never return tasks from projects the user cannot read | high | covered | test_search.py search_never_shows_another_users_tasks |
| S33 | Image preview never returns original; non-images 422 | medium | new, not automated yet | image previews |
| S34 | Project background upload rejects non-image and oversized images | medium | new, not automated yet | project background upload |
| S35 | Unauthenticated login brute force is rate-limited | medium | covered | test_login_limit.py (8 tests with the real limit) |
| S36 | Admin endpoints hidden from non-admin users | medium | new, not automated yet | admin endpoints need a licensed instance (API description); not used by this team |
| S37 | Kanban bucket limit enforced on drag | medium | new, now a test | test_ai_suggested.py (API part; the website message is not checked) |
| S38 | Deleting a task in UI offers undo | medium | new, not automated yet | undo after delete in the website |
| S39 | Keyboard-only task workflow | medium | covered | test_accessibility.py (keyboard login, mark done, board, search, axe WCAG 2.2 AA) |
| S40 | Webhook HMAC signature verifiable and no retry on failure | low | new, not automated yet | webhook signature: needs a receiving server |
