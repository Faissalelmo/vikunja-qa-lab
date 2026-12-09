"""Accessibility: automatic checks with axe-core (WCAG 2.2 level A and AA rules) and keyboard-only use.

axe finds about a third of real problems, so it does not replace a person: every problem it reported was
looked at by hand (docs/accessibility.md). Known problems are findings A1 to A6. A new problem on any page fails
`test_page_has_no_new_problems`; a fixed one makes its expected failure pass, which pytest also reports.
axe runs in Chromium only (its rules do not depend on the engine); the keyboard tests run in all three engines.
"""
import re
import sys

import httpx
import pytest
from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import expect

from tests.vikunja import PASSWORD, URL, new_user

WCAG = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]
KNOWN = {
    "color-contrast": "A1: some text has too little contrast (sidebar links 4.15:1, grey help text 4.39:1, footer 1.33:1)",
    "link-in-text-block": "A2: a link inside a sentence looks like the text around it (1.05:1, not underlined)",
    "target-size": "A3: two buttons are smaller than 24 x 24 px (show password 20 x 24, magic prefix help 16 x 16)",
    "aria-prohibited-attr": "A4: the description editor has a label but no role, so screen readers may not say it",
    "list": "A5: the task list has a <div> directly inside a <ul>",
}
# Where each known problem was seen on 2026-12-07.
SEEN = {"color-contrast": "home", "link-in-text-block": "labels", "target-size": "login",
        "aria-prohibited-attr": "task", "list": "list"}


@pytest.fixture
def browser_context_args(browser_context_args):
    return {**browser_context_args, "viewport": {"width": 1400, "height": 950}, "locale": "en-US"}


@pytest.fixture(scope="module")
def world():
    me = new_user()
    project = me.ok(me.post("/projects", {"title": "Accessible project"}))
    task = me.ok(me.post(f"/projects/{project['id']}/tasks", {"title": "Accessible task", "description": "<p>Hello</p>"}))
    views = {v["view_kind"]: v["id"] for v in me.ok(me.get(f"/projects/{project['id']}/views"))["items"]}
    pages = {"login": "/login", "register": "/register", "home": "/", "projects": "/projects",
             "list": f"/projects/{project['id']}/{views['list']}", "kanban": f"/projects/{project['id']}/{views['kanban']}",
             "table": f"/projects/{project['id']}/{views['table']}", "task": f"/tasks/{task['id']}",
             "settings": "/user/settings/general", "labels": "/labels", "teams": "/teams", "trash": "/trash"}
    return {"me": me, "project": project, "task": task, "views": views, "pages": pages}


def log_in(page, user):
    page.goto(URL + "/login")
    page.evaluate("t => localStorage.setItem('token', t)", user.token)


def problems(page, world, name):
    if name not in ("login", "register"):
        log_in(page, world["me"])
    page.goto(URL + world["pages"][name])
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(500)  # let the last parts of the page appear
    result = Axe().run(page, options={"runOnly": {"type": "tag", "values": WCAG}})
    return {v["id"]: [n["target"] for n in v["nodes"]] for v in result.response["violations"]}


# ---------- automatic checks (axe) ----------

PAGES = ["login", "register", "home", "projects", "list", "kanban", "table", "task", "settings", "labels", "teams", "trash"]


@pytest.mark.only_browser("chromium")
@pytest.mark.parametrize("name", PAGES)
def test_page_has_no_new_problems(page, world, name):
    found = problems(page, world, name)
    new = {rule: where for rule, where in found.items() if rule not in KNOWN}
    assert not new, f"new accessibility problems on {name}: {new}"


@pytest.mark.only_browser("chromium")
@pytest.mark.parametrize("rule", list(KNOWN))
def test_known_problem_is_fixed(page, world, rule, request):
    request.applymarker(pytest.mark.xfail(strict=True, reason=KNOWN[rule]))
    found = problems(page, world, SEEN[rule])
    assert rule not in found, f"{rule} on {SEEN[rule]}: {found[rule]}"


# ---------- keyboard only (all engines) ----------

# WebKit on Windows, like Safari with its default settings, skips links when Tab is pressed: only fields and
# buttons. WebKit on Linux (GitHub Actions) stops on links too, as seen in the first run there on 2026-12-09.
LINKS_GET_TAB = {"chromium": True, "firefox": True, "webkit": sys.platform.startswith("linux")}


def test_login_with_keyboard_only(page, world, browser_name):
    page.goto(URL + "/login")
    page.locator("#username").focus()  # the page puts the cursor there itself in Chromium; not in every engine
    page.keyboard.type(world["me"].name)
    if LINKS_GET_TAB[browser_name]:
        page.keyboard.press("Tab")  # "Forgot your password?" comes first, as on the screen (it sits above the field)
    page.keyboard.press("Tab")
    expect(page.locator("#password")).to_be_focused()
    page.keyboard.type(PASSWORD)
    page.keyboard.press("Enter")
    expect(page.get_by_role("button", name=re.compile(world["me"].name))).to_be_visible()


def test_first_tab_reaches_skip_link_and_it_jumps_to_the_content(page, world, browser_name):
    if not LINKS_GET_TAB[browser_name]:
        pytest.skip("WebKit skips links on Tab, like Safari by default; a Safari user turns on 'Press Tab to highlight each item'")
    log_in(page, world["me"])
    page.goto(URL + f"/tasks/{world['task']['id']}")
    page.wait_for_load_state("networkidle")
    page.keyboard.press("Tab")
    expect(page.get_by_role("link", name="Skip to main content")).to_be_focused()
    page.keyboard.press("Enter")
    page.keyboard.press("Tab")
    focused = page.evaluate("document.activeElement.closest('nav, .menu-container, aside') === null")
    assert focused, "after the skip link, the next Tab is still in the menu"


def test_mark_task_done_with_keyboard_only(page, world):
    me = world["me"]
    task = me.ok(me.post(f"/projects/{world['project']['id']}/tasks", {"title": "Keyboard task"}))
    log_in(page, me)
    page.goto(URL + f"/tasks/{task['id']}")
    page.wait_for_load_state("networkidle")
    for _ in range(80):
        page.keyboard.press("Tab")
        if page.evaluate("(document.activeElement.innerText || '').toLowerCase().includes('done')"):
            break
    else:
        pytest.fail("80 Tabs did not reach 'Mark task done!'")
    page.keyboard.press("Enter")
    expect(page.get_by_role("button", name="Mark as undone")).to_be_visible()
    assert me.ok(me.get(f"/tasks/{task['id']}"))["done"] is True


def test_board_column_can_be_changed_without_dragging(page, world):
    """WCAG 2.2 (2.5.7): what is done by dragging must also be possible without it."""
    me = world["me"]
    task = me.ok(me.post(f"/projects/{world['project']['id']}/tasks", {"title": "No drag task"}))
    log_in(page, me)
    page.goto(URL + f"/tasks/{task['id']}")
    page.locator(".heading, .subtitle, .task-view").get_by_text("To-Do", exact=True).first.click()
    page.get_by_text("Doing", exact=True).click()
    expect(page.locator(".task-view").get_by_text("Doing", exact=True).first).to_be_visible()
    kanban = world["views"]["kanban"]
    buckets = httpx.get(f"{URL}/api/v1/projects/{world['project']['id']}/views/{kanban}/tasks", headers=me.h).json()
    assert task["id"] in [t["id"] for b in buckets if b["title"] == "Doing" for t in (b["tasks"] or [])]


def test_search_opens_with_ctrl_k_and_has_the_cursor(page, world, browser_name):
    log_in(page, world["me"])
    page.goto(URL + "/")
    page.wait_for_load_state("networkidle")
    # Playwright's WebKit says it is a Mac, so the app listens for Cmd+K there, as it should for Mac users.
    page.keyboard.press("Meta+k" if browser_name == "webkit" else "Control+k")
    expect(page.get_by_placeholder(re.compile("Type a command or search"))).to_be_focused()


A6 = "A6: at 320 px the Add button next to 'Add a task' is cut off, so the page scrolls sideways (3 to 32 px)"


@pytest.mark.parametrize("name", ["home", "list", "task"])
def test_no_sideways_scrolling_at_320_px(page, world, name, browser_name, request):
    """WCAG 1.4.10 (reflow): usable at 320 px wide, like a phone or a 400% zoom."""
    # Where A6 was seen: on 2026-12-07 on Windows, and on 2026-12-09 on Linux (GitHub Actions), where wider fonts
    # make the home page 1 px too wide in Chromium too.
    if name == "list" or (name == "home" and (browser_name == "firefox" or (browser_name == "chromium" and sys.platform.startswith("linux")))):
        request.applymarker(pytest.mark.xfail(strict=True, reason=A6))
    page.set_viewport_size({"width": 320, "height": 640})
    log_in(page, world["me"])
    page.goto(URL + world["pages"][name])
    page.wait_for_load_state("networkidle")
    assert page.evaluate("document.documentElement.scrollWidth") <= 320
