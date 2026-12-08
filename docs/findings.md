# Findings

Every finding is reproduced at least twice, checked against the known issues and the newest code where possible.
**Nothing has been sent to the Vikunja project.** Status "candidate" means: could be reported, after the project owner's OK.

| ID | What | Type | Status |
|---|---|---|---|
| F1 | Changing one field in the website resends every field and silently undoes a change made in another tab | Possible bug | Candidate, related to #3392 |
| F2 | A link share with Admin level cannot share the project or erase from trash, but the help page says link shares get the same levels | Docs differ from the app | Candidate (documentation) |
| F3 | On SQLite, parallel writes fail with "database is locked" (HTTP 500) | Known limitation | Not new: the app reports `concurrent_writes: false`; also see #4512 |
| F4 | The API accepts priority -1 and 6; the website offers 0 to 5 | Question | Ask before calling it a bug |
| F5 | In search, `%` and `_` act as wildcards: "file_name" also finds "filexname", "%" finds every task | Possible bug (small) | Candidate; no matching issue found |
| F6 | Uploading a file over 20 MB is refused correctly, but the message says the limit is "0 bytes" | Bug (small) | Candidate; cause found in the code, no matching issue found |
| F7 | A change that changes nothing (same priority, same title) gets 304 "Not Modified" with an empty body; the API description lists only 200 | Question | Found in phase 4; ask before calling it a bug |
| F8 | The help page says the filter option "Include Tasks which don't have a value set" is on by default; the website starts with it off, and the API reference says its default is false | Docs differ from the app | Phase 8, found from an AI-suggested idea (S31); see [ai_suggested_tests.md](ai_suggested_tests.md) |
| Q1 | API tokens keep working after a password change (sessions end) | Question | The help page does not say; not a bug |
| A1 | Some text has too little contrast (sidebar links 4.15:1, grey help text 4.39:1, footer 1.33:1) | Accessibility (WCAG AA) | Phase 5, see [accessibility.md](accessibility.md) |
| A2 | "Create a label." / "Create a team." links look the same as the sentence around them | Accessibility (WCAG A) | Phase 5 |
| A3 | "Show password" (20 x 24 px) and "magic prefixes" help (16 x 16 px) are smaller than 24 x 24 | Accessibility (WCAG 2.2 AA) | Phase 5 |
| A4 | The description editor has a label but no role for screen readers | Accessibility (WCAG A) | Phase 5 |
| A5 | The task list has a `<div>` directly inside a `<ul>` | Accessibility (WCAG A) | Phase 5 |
| A6 | At 320 px the Add button is cut off and the page scrolls sideways (3 to 32 px) | Accessibility (WCAG AA) | Phase 5 |
| S1 | The website sends no protective headers (CSP, X-Frame-Options, nosniff, Referrer-Policy); another site can show it in a frame | Question (hardening) | Phase 5, see [security.md](security.md); the admin can add them in a web server |
| K2 | A single request, not sent in parallel, sometimes fails with "database is locked" (500) | Known bug | Already reported: #4512. Seen 3 times in phase 5 test set-ups (once while creating a team), on a database grown by the load tests; a rerun passed |
| K1 | Undo after completing a repeating task moves the date again (Dec 5 -> 6 -> 7) | Known bug | Already reported: #4361 |

## F1: a change made in another tab is silently lost

1. Open the same task in tab 1 and tab 2.
2. Tab 1: change the title to "Renamed", save.
3. Tab 2 (not reloaded): change only the priority.
4. **Expected:** title "Renamed", new priority, or a warning that the task changed.
5. **Actual:** title is back to the old one, new priority, message "The task was saved successfully." 3 runs out of 3, v2.8.0, Edge.

Cause seen in the request: tab 2 sends a JSON Patch with **every field** (`add /title "old title"`, `/description`, `/due_date` ...), not only the priority.
The `main` branch on 2026-12-04 still builds the request this way (`frontend/src/client/queries/taskMutations.ts`, `taskPatchBody`). Not run on `main`.
#3392 asks the server to support `If-Match`, for API clients; it does not describe the website resending every field.

**Phase 3 (2026-12-07):** `test_web.py::test_change_in_second_tab_keeps_change_from_first_tab` repeats it in Chromium, Firefox and WebKit. There tab 2 clicks "Mark task done!" instead of changing the priority: the task is done, and the title is back to the old one. So the problem is in the website itself, not in one browser.

## F2: link shares with Admin level

Our permission table (tests/test_permissions.py) follows the help page "Permissions". 117 of 120 cases match it.
The 3 that do not: a link share with Admin level gets 403 when it shares with a user, creates a link share, or erases a task from the trash.
The v2.8.0 code refuses these on purpose ("Link shares aren't allowed to do anything", "Link shares have no trash").
So the app is safe here; the help page should say that link shares cannot manage sharing or the trash. Note: the same link share **can** delete the whole project.

## F3: parallel writes on SQLite

20 task creations, 10 at a time: some return 500, the log says `database is locked`. No task is lost and none is created twice.
Vikunja documents this in its code (`/info` -> `concurrent_writes: false`, clients should send writes one by one).
Risk for a team: two people saving at the same moment can get an error. Use PostgreSQL or MySQL for a team.

**Measured in phase 4 ([load.md](load.md)), two runs:** with people working normally, no failed save up to 10 people; from 25 people some saves fail (2.3% of saves at 50 people, 3.7% and 6.1% at 100). Saves only, at a fixed speed: 0 to 0.3% fail at 10 per second, 4.2% at 20, 14% at 40, 44% at 80. Every failure is a 500 with "unexpected error occurred" (the cause is only in the server log), and the failed save is not saved; every "created" answer is a saved task.

## F4: priority range

`POST /projects/{id}/tasks` with priority -1 or 6 returns 201. The API description gives no range; the website offers 0 to 5.
Next step: see what the website shows for such a task before deciding.

## F5: `%` and `_` in the search text are wildcards

1. Make two tasks: "file_name check" and "filexname".
2. `GET /api/v2/tasks?q=file_name`.
3. **Expected:** only "file_name check". The filter docs call `q` a "simple text search".
4. **Actual:** both tasks. `q=%` and `q=_` return every task. 3 runs out of 3.

Cause: `pkg/db/helpers.go` `ILIKE()` puts the text straight into the LIKE pattern (`"%" + search + "%"`) without escaping `%` and `_`. Still true on `main` on 2026-12-04.
**Not a security hole:** the query is parameterised, and text like `' OR 1=1 --` finds nothing (tested). Users only see their own tasks either way.
Test: `tests/test_search.py::test_search_special_characters_are_matched_literally` (marked as expected to fail).

## F6: the file size message says "0 bytes"

1. Upload a file of 20 MB + 1 byte to a task (`/info` says `max_file_size: "20MB"`).
2. **Expected:** refused, with a message giving the real limit.
3. **Actual:** refused correctly (code 4012, the other files in the same request still upload), but the message is
   "The task attachment exceeds the configured file size of **0 bytes**, filesize was 20971521".

Cause: `pkg/models/error.go` builds the message with `config.FilesMaxSize.GetInt64()`; the setting is the text "20MB", which reads as 0. Still true on `main` on 2026-12-04.
Only the message is wrong; the limit itself works (19 MB accepted, 20 MB + 1 refused).
Test: `tests/test_attachments.py::test_size_error_message_states_the_real_limit` (marked as expected to fail).

## Q1: API tokens after a password change

The API description says a password change ends **all sessions**, and it does (old login: 401). API tokens are not sessions and keep working.
Many products work this way. The help page does not say, so this is a question. Advice for a team: after a leak, delete API tokens by hand as well.
Also seen: a token can be created with an expiry date in the past (201); it is refused when used (401).

## F7: a change that changes nothing gets 304

1. Task with priority 2. Send `PATCH /api/v2/tasks/{id}` (JSON Merge Patch) with `{"priority": 2}`.
2. **Expected (API description):** 200 with the task. The description lists only 200 for this request; it mentions 304 only for **reading** a task with `If-None-Match`.
3. **Actual:** 304 "Not Modified" with an empty body. Same with the same title. A real change (`{"priority": 3}`) gets 200.

Found by the load test (phase 4): one "change task" step picked the priority the task already had.
Nothing is lost, so this is a question, not a bug. Possible cause: the API library may do this on purpose for unchanged updates; not checked in the code.
Risk: a script that always reads the answer as JSON fails on a harmless change. Test: `test_tasks.py::test_change_to_the_same_value_answers_200_with_the_task`.

## F8: the filter option for tasks without a value

- **Help page** (vikunja.io/help/filters): "'Include Tasks which don't have a value set' is on by default."
- **API reference** (vikunja.io/docs/filters): `filter_include_nulls`, "Default: `false`."
- **What the app does (v2.8.0):** the website's Filters window shows the box unchecked, in Chromium, Firefox and WebKit. Test: `test_s31_filter_option_for_tasks_without_a_value_starts_on` (xfail, strict).
- **Why it matters:** a user who trusts the help page expects `assignees in sarah` to also list tasks with no assignee, and does not see them.
- **Related, closed issues:** #1610 and #1781 are about the same option. Neither is about its default.
- **Next step:** ask which is intended. Most likely the help page is out of date. Not reported (needs the project owner's OK).

## What passed (phase 2, part 2)

- **Login:** wrong password and unknown user give the same answer, so usernames cannot be guessed. Fake and missing tokens get 401.
- **Passwords:** the current password is needed to change it. Limits work as described: 8 characters minimum, 72 **bytes** maximum (36 accented letters pass, 40 do not).
- **API tokens:** shown once only; limited to their permissions; only the owner's tasks; expired and deleted tokens refused; other users cannot delete them.
- **Search and filters:** case-insensitive, searches descriptions, never shows another user's tasks. `&&`, `||`, brackets, `in`, `like`, dates with `now+7d`, labels, `filter_include_nulls`, sorting and pages all match the docs. Broken filters get a clear 400.
- **Files:** who can download, upload and delete matches the help page for 7 kinds of users. An attachment cannot be read through another task. Deleting removes the file from disk. `../../` is removed from file names. HTML files are sent as downloads with `nosniff`.
