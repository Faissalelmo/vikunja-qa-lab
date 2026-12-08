# Manual session 1: first visit as a new user

- **Mission:** explore projects, tasks and dates to find anything wrong or confusing.
- **Time:** 30 minutes. **App:** http://127.0.0.1:3456
- **Tester:** project owner, guided step by step by the AI assistant
- **Date and browser:** 2026-12-04, Chrome, app shown in French

| # | Try | What I saw | Problem? (yes/no/not sure) |
|---|---|---|---|
| 1 | Create an account, log out, log in | Logout and login worked. Same page as before. | no |
| 2 | Create a project, then 3 tasks | Project "Test project 1" created. Tasks A, B and C all visible, in that order. | no |
| 3 | Give a task a due date, reload the page: is it the same? | Task A: due Thursday, December 10, 2026 at 18:00 (shown as "in 6 days"). After F5: still December 10 at 18:00. | no |
| 4 | Make a task repeat every day, mark it done: what is the new date? | *AI.* Task B due Dec 5 09:00, repeat every day. After "done": still open, due Dec 6 09:00, as the docs say ([screen](s01/e_after_done.png)). Then on Task C: done, then UNDO: the date moved again, Dec 5 -> 6 -> 7, instead of back to Dec 5 ([screen](s01/f_after_undo.png)). | Undo: yes, already known (#4361) |
| 5 | Use a very long title (300 letters), then only spaces | *AI.* 300 letters accepted and shown on 3 lines ([screen](s01/h_titles.png)). Only spaces: refused, "Please specify a title." | no |
| 6 | On the board (Kanban), move a card, reload | *AI.* Task A dragged To-Do -> Doing, still in Doing after reload ([screen](s01/j_kanban_reload.png)). Dragged to Done: the task became done. | no |
| 7 | Search for a task in CAPITALS and with part of its name | *AI.* "TASK B", "task b" and "Task B" all find Task B, typed or pasted with Ctrl+V. A first try said "No results", but that came from the test tool, which put the text in without the events a person makes. | no (tool mistake) |
| 8 | Delete a task: can you get it back? | *AI.* Deleted with no confirmation, but it goes to Trash with UNDO and "30 days left". Restore brought it back ([screen](s01/m_trash.png)). | no |
| 9 | Open the same task in two tabs, change it in both | *AI.* Tab 1 renames the task. Tab 2, opened before, changes only the priority. The new name is lost with no warning, 3 runs out of 3. Tab 2 sends every field again (JSON patch with the old title) ([screen](s01/n_two_tabs.png)). | yes, possible new bug, related to #3392 |
| 10 | Your own idea | *AI.* Title with web code `<b>bold</b> <img src=x onerror=alert(1)>`: shown as plain text, not run ([screen](s01/o_html_title.png)). | no |

**Who did what:** steps 1 to 3 by the project owner in Chrome, by hand. Steps 4 to 10 by the AI assistant in Microsoft Edge, driven by scripts (Playwright), with its own fake account. Window size 1400 x 950, app in English.

**Most surprising thing:** step 9. Changing one field in one tab silently undoes a change made in another tab. Before any report: check whether the newest version still does it, read #3392 again, and get the project owner's OK.

## Other notes

- Home page in French, but some text is in English: "Coffee and tasks", "Trash", "My Open Tasks". Not sure: check whether these are missing translations or names chosen by the app.
- The task page shows "#1" while its address is /tasks/16. Normal: #1 is the number inside the project, 16 the number in the whole app.
- At step 3 the app was in English, at step 1 it was mostly in French. The tester changed it by hand: not a bug.
- Step 4: in the browser's time zone data, Morocco is UTC+0 on 5 December 2026, so 09:00 stored as 09:00 UTC is correct.
- The AI's saved login stopped working after other browser windows used it. Expected: Vikunja replaces the login key when it is refreshed.
