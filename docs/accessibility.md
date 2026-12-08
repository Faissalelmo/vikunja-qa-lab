# Accessibility (phase 5)

**Question:** can people who use a keyboard, a screen reader, a small screen or zoom use Vikunja v2.8.0?
**Standard:** WCAG 2.2, levels A and AA. **Tests:** `tests/test_accessibility.py`. Date: 2026-12-07.

## How we checked

1. **axe-core 4.14.1** (through `axe-playwright-python`) on 12 pages: login, register, home, projects, list, board, table, task, settings, labels, teams, trash. Chromium, 1400 x 950, English.
2. **Every axe result looked at by hand** (element, colors, sizes, screenshot), because automatic tools also report false problems, and find only part of the real ones.
3. **What axe cannot check, tested by hand and then as tests, in Chromium, Firefox and WebKit:** keyboard-only login, the skip link, marking a task done with the keyboard, the search shortcut, moving a board card without dragging, and a 320 px wide window (a phone, or 400% zoom).

Not checked: a real screen reader (NVDA, VoiceOver), voice control, high-contrast mode, the mobile and desktop apps.

## Problems found (all real after checking by hand)

| ID | What | WCAG rule | Where | Who is affected |
|---|---|---|---|---|
| A1 | Text with too little contrast: blue sidebar links 4.15:1 and grey help text 4.39:1 (need 4.5:1); "Powered by Vikunja" 1.33:1 | 1.4.3 Contrast (AA) | Sidebar on most pages, empty Labels and Teams pages | People with low vision |
| A2 | The "Create a label." / "Create a team." link inside a sentence has the same look as the text around it (1.05:1, not underlined) | 1.4.1 Use of color (A) | Empty Labels and Teams pages | People who do not see colors well |
| A3 | Two buttons smaller than 24 x 24 px: "show password" 20 x 24, "magic prefixes" help 16 x 16 | 2.5.8 Target size (AA, new in 2.2) | Login, register, home, list, table | People with shaky hands, touch screens |
| A4 | The description editor has a label but no role, so a screen reader may not announce it as a text field | 4.1.2 Name, role, value (A) | Task page | Screen reader users |
| A5 | The task list has a `<div>` directly inside a `<ul>`, so a screen reader may count the list items wrongly | 1.3.1 Info and relationships (A) | List view | Screen reader users |
| A6 | At 320 px wide, the "+" (Add) button next to "Add a task" is cut off, so the page scrolls sideways (3 to 32 px) | 1.4.10 Reflow (AA) | List view in all engines, home in Firefox | Phone users, people who zoom |

All six are small: each has a workaround (Enter instead of the "+" button, for example), and none blocks a task completely.

## What works

- **Keyboard only:** login, the skip link, opening a task and marking it done (34 Tab presses from the top of the task page, because the sidebar comes first), the search shortcut (Ctrl+K, Cmd+K on a Mac). On the login page, focus was visible on every element (blue ring, or blue border on fields); other pages were not checked element by element.
- **Without dragging:** a task's board column can be changed from the task page ("To-Do" menu next to the project name), as WCAG 2.2 asks (2.5.7).
- **Page language, page titles, button and link names, form labels, headings, images:** axe found no problem on any of the 12 pages.
- **Board (Kanban):** no problem found by axe.
- **320 px:** home (Chromium, WebKit) and the task page fit without sideways scrolling.

## Notes that are not problems

- On the login page, Tab goes from the username to "Forgot your password?" before the password field. On the screen, that link sits above the field, so the order matches what you see (WCAG 2.4.3 is met). It surprised our first test.
- WebKit, like Safari with its default settings, does not stop on links when Tab is pressed. The skip-link test is skipped there; a Safari user turns on "Press Tab to highlight each item".
- An "Add this app to your home screen" banner appears at 320 px; it can be closed with its X button.
