"""Website tests: the main user journeys, run in Chromium, Firefox and WebKit (Safari's engine).

Each test makes its own fake user through the API, then works in the website like a person would.
The result is checked twice: on the page after a reload, and through the API, so we know it was saved.
Expected results come from the Vikunja help pages and from what the website itself shows.
"""
import re
import time
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from playwright.sync_api import expect

from tests.vikunja import PASSWORD, URL, new_user


@pytest.fixture
def browser_context_args(browser_context_args):
    # Same window, language and time zone in every engine, so results can be compared.
    return {**browser_context_args, "viewport": {"width": 1400, "height": 950},
            "locale": "en-US", "timezone_id": "UTC"}


@pytest.fixture
def me():
    return new_user()


def log_in(page, user):
    """Skip the login form: put the user's login key where the website keeps it."""
    page.goto(URL + "/login")
    page.evaluate("t => localStorage.setItem('token', t)", user.token)


def make_project(user, title="Web project"):
    return user.ok(user.post("/projects", {"title": title}))


def make_task(user, project, title):
    return user.ok(user.post(f"/projects/{project['id']}/tasks", {"title": title}))


def wait_until(check, seconds=10):
    end = time.monotonic() + seconds
    while not check():
        assert time.monotonic() < end, "waited too long"
        time.sleep(0.2)


def view_id(user, project, kind):
    views = user.ok(user.get(f"/projects/{project['id']}/views"))["items"]
    return next(v["id"] for v in views if v["view_kind"] == kind)


# ---------- login ----------

def test_login_form_and_logout(page, me):
    page.goto(URL + "/login")
    page.locator("#username").fill(me.name)
    page.locator("#password").fill(PASSWORD)
    page.get_by_role("button", name="Login").click()
    expect(page.get_by_role("button", name=re.compile(me.name))).to_be_visible()

    page.get_by_role("button", name=re.compile(me.name)).click()
    page.get_by_text("Logout").click()
    expect(page).to_have_url(re.compile(r"/login"))
    page.goto(URL + "/projects")
    expect(page).to_have_url(re.compile(r"/login"))  # logged out means the pages are closed again


def test_wrong_password_is_refused_with_a_message(page, me):
    page.goto(URL + "/login")
    page.locator("#username").fill(me.name)
    page.locator("#password").fill("Wrong-pass-1")
    page.get_by_role("button", name="Login").click()
    expect(page.get_by_text(re.compile("wrong", re.I))).to_be_visible()
    expect(page).to_have_url(re.compile(r"/login"))


# ---------- projects and tasks ----------

def test_create_project_and_tasks_keeps_them_after_reload(page, me):
    log_in(page, me)
    page.goto(URL + "/projects/new")
    page.get_by_placeholder(re.compile("project", re.I)).fill("Groceries")
    page.get_by_role("button", name="Create").click()
    expect(page).to_have_url(re.compile(r"/projects/\d+/\d+"))

    box = page.get_by_placeholder(re.compile("Add a task"))
    for title in ("Milk", "Bread", "Eggs"):
        box.fill(title)
        box.press("Enter")
        expect(page.locator(".tasks").get_by_text(title, exact=True)).to_be_visible()

    page.reload()
    for title in ("Milk", "Bread", "Eggs"):
        expect(page.locator(".tasks").get_by_text(title, exact=True)).to_be_visible()

    project = next(p for p in me.ok(me.get("/projects"))["items"] if p["title"] == "Groceries")
    saved = me.ok(me.get(f"/projects/{project['id']}/views/{view_id(me, project, 'list')}/tasks"))["items"]
    assert sorted(t["title"] for t in saved) == ["Bread", "Eggs", "Milk"]


def test_blank_task_title_cannot_be_added(page, me):
    project = make_project(me)
    log_in(page, me)
    page.goto(URL + f"/projects/{project['id']}")
    box = page.get_by_placeholder(re.compile("Add a task"))
    box.fill("     ")
    box.press("Enter")
    expect(page.get_by_text("Please specify a title.")).to_be_visible()
    assert me.ok(me.get(f"/projects/{project['id']}/views/{view_id(me, project, 'list')}/tasks"))["items"] == []


def test_due_date_from_picker_is_saved(page, me):
    project = make_project(me)
    task = make_task(me, project, "Pay rent")
    log_in(page, me)
    page.goto(URL + f"/tasks/{task['id']}")
    page.get_by_role("button", name="Set due date").click()
    page.get_by_text("Tomorrow", exact=True).click()
    page.get_by_role("button", name="17:00").click()
    page.get_by_role("button", name="Confirm").click()
    expect(page.get_by_text("The task was saved successfully.")).to_be_visible()

    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).date()
    saved = me.ok(me.get(f"/tasks/{task['id']}"))["due_date"]
    assert datetime.fromisoformat(saved.replace("Z", "+00:00")) == datetime(
        tomorrow.year, tomorrow.month, tomorrow.day, 17, 0, tzinfo=timezone.utc)

    page.reload()
    # The page shows the date as relative words ("in a day"), so after a reload we check it is still set.
    expect(page.get_by_role("button", name="Remove due date")).to_be_visible()


def test_mark_done_from_task_page(page, me):
    project = make_project(me)
    task = make_task(me, project, "Call the bank")
    log_in(page, me)
    page.goto(URL + f"/tasks/{task['id']}")
    page.get_by_role("button", name="Mark task done!").click()
    expect(page.get_by_role("button", name="Mark as undone")).to_be_visible()
    assert me.ok(me.get(f"/tasks/{task['id']}"))["done"] is True
    page.reload()
    expect(page.get_by_role("button", name="Mark as undone")).to_be_visible()


def test_title_with_web_code_is_shown_as_text(page, me):
    project = make_project(me)
    title = '<b>bold</b> <img src=x onerror="window.hacked=1">'
    task = make_task(me, project, title)
    log_in(page, me)
    page.goto(URL + f"/tasks/{task['id']}")
    expect(page.get_by_role("heading", name="Title")).to_have_text(title)
    page.wait_for_load_state("networkidle")  # Firefox on Linux: opening the next page too early stopped it (NS_BINDING_ABORTED)
    page.goto(URL + f"/projects/{project['id']}")
    expect(page.locator(".tasks").get_by_text("<b>bold</b>", exact=False)).to_be_visible()
    assert page.evaluate("window.hacked") is None


# ---------- board ----------

def test_kanban_drag_to_doing_is_saved(page, me):
    project = make_project(me)
    task = make_task(me, project, "Write report")
    kanban = view_id(me, project, "kanban")
    log_in(page, me)
    page.goto(URL + f"/projects/{project['id']}/{kanban}")

    card = page.locator(".kanban-card", has_text="Write report")
    doing = page.locator(".bucket", has=page.locator(".bucket-header", has_text="Doing"))
    card.drag_to(doing.locator(".tasks, .bucket-footer").first)
    expect(doing.locator(".kanban-card", has_text="Write report")).to_be_visible()

    page.reload()
    expect(doing.locator(".kanban-card", has_text="Write report")).to_be_visible()
    # API v2 lists the board's tasks without their column, so the columns are read from API v1.
    buckets = httpx.get(f"{URL}/api/v1/projects/{project['id']}/views/{kanban}/tasks", headers=me.h).json()
    in_doing = next(b for b in buckets if b["title"] == "Doing")
    assert [t["id"] for t in in_doing["tasks"] or []] == [task["id"]]


# ---------- search ----------

@pytest.mark.parametrize("typed", ["WATER PLANTS", "water", "Plants"])
def test_search_bar_finds_task_whatever_the_case(page, me, typed):
    project = make_project(me, "Home")
    make_task(me, project, "Water plants")
    log_in(page, me)
    page.goto(URL + "/")
    page.get_by_title("Open the search/quick action bar").click()
    page.get_by_placeholder(re.compile("Type a command or search")).press_sequentially(typed)
    expect(page.locator(".quick-actions").get_by_text("Water plants")).to_be_visible()


# ---------- trash ----------

def test_deleted_task_goes_to_trash_and_can_be_restored(page, me):
    project = make_project(me)
    task = make_task(me, project, "Old note")
    log_in(page, me)
    page.goto(URL + f"/tasks/{task['id']}")
    page.get_by_role("button", name="Delete").click()
    expect(page).to_have_url(re.compile(rf"/projects/{project['id']}/"))
    assert me.get(f"/tasks/{task['id']}").status_code == 404

    page.goto(URL + "/trash")
    row = page.locator("li.trashed-task", has_text="Old note")
    expect(row).to_contain_text("30 days left")
    row.get_by_role("button", name="Restore").click()
    expect(row).to_have_count(0)
    assert me.ok(me.get(f"/tasks/{task['id']}"))["title"] == "Old note"


# ---------- rights ----------

def test_read_only_member_sees_no_edit_buttons(page, me):
    project = make_project(me, "Shared")
    task = make_task(me, project, "Shared task")
    reader = new_user()
    me.ok(me.post(f"/projects/{project['id']}/users", {"username": reader.name, "permission": 0}))
    log_in(page, reader)
    page.goto(URL + f"/tasks/{task['id']}")
    expect(page.get_by_text("Shared task").first).to_be_visible()
    for name in ("Mark task done!", "Delete", "Set due date", "Assign to user"):
        expect(page.get_by_role("button", name=name)).to_have_count(0)
    expect(page.get_by_placeholder(re.compile("Add a task"))).to_have_count(0)


# ---------- two tabs (finding F1) ----------

@pytest.mark.xfail(strict=True, reason="Possible bug F1: a change made in another tab is silently lost")
def test_change_in_second_tab_keeps_change_from_first_tab(page, me):
    project = make_project(me)
    task = make_task(me, project, "Original name")
    log_in(page, me)
    tab2 = page.context.new_page()
    page.goto(URL + f"/tasks/{task['id']}")
    tab2.goto(URL + f"/tasks/{task['id']}")
    expect(tab2.get_by_text("Original name").first).to_be_visible()

    heading = page.get_by_role("heading", name="Title")
    heading.fill("New name")
    heading.press("Enter")
    wait_until(lambda: me.ok(me.get(f"/tasks/{task['id']}"))["title"] == "New name")  # tab 1 saved its change

    tab2.get_by_role("button", name="Mark task done!").click()
    expect(tab2.get_by_role("button", name="Mark as undone")).to_be_visible()

    saved = me.ok(me.get(f"/tasks/{task['id']}"))
    assert saved["done"] is True
    assert saved["title"] == "New name"
