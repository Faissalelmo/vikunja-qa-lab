"""Search, filters, sorting, pages and saved filters on GET /tasks.

Expected results come from the API description (GET /tasks, SavedFilter) and the docs page
"Filter API Reference" (vikunja.io/docs/filters): operators, &&/||, brackets, date math, filter_include_nulls.
"""
from datetime import datetime, timedelta, timezone

import pytest

from tests.vikunja import new_user

NOW = datetime.now(timezone.utc)


@pytest.fixture(scope="module")
def world():
    """One user with five known tasks, and a stranger whose task must never show up."""
    me, stranger = new_user(), new_user()
    p = me.ok(me.post("/projects", {"title": "Search"}))["id"]

    def task(**f):
        return me.ok(me.post(f"/projects/{p}/tasks", f))

    tasks = {
        "milk": task(title="Buy milk", priority=1, due_date=(NOW + timedelta(days=3)).isoformat()),
        "rent": task(title="Pay rent", priority=4, due_date=(NOW + timedelta(days=10)).isoformat()),
        "mom": task(title="Call mom about MILK", priority=5),
        "zebra": task(title="Read notes", description="<p>the word zebra is only here</p>"),
        "file": task(title="file_name check"),
    }
    me.ok(me.merge(f"/tasks/{tasks['mom']['id']}", {"done": True}))
    label = me.ok(me.post("/labels", {"title": "urgent"}))
    me.ok(me.post(f"/tasks/{tasks['rent']['id']}/labels", {"label_id": label["id"]}))

    sp = stranger.ok(stranger.post("/projects", {"title": "Private"}))["id"]
    stranger.ok(stranger.post(f"/projects/{sp}/tasks", {"title": "Stranger milk", "priority": 5}))
    return {"me": me, "stranger": stranger, "project": p, "tasks": tasks, "label": label["id"]}


def titles(world, **params):
    me = world["me"]
    return sorted(t["title"] for t in me.ok(me.get("/tasks", params=params))["items"])


# ---------- simple search (q) ----------

def test_search_ignores_upper_and_lower_case(world):
    assert titles(world, q="milk") == ["Buy milk", "Call mom about MILK"]
    assert titles(world, q="MILK") == ["Buy milk", "Call mom about MILK"]


def test_search_looks_in_descriptions_too(world):
    assert titles(world, q="zebra") == ["Read notes"]


def test_search_never_shows_another_users_tasks(world):
    assert "Stranger milk" not in titles(world, q="milk")
    assert "Stranger milk" not in titles(world, filter="priority >= 0")


def test_search_text_that_looks_like_sql_is_just_text(world):
    assert titles(world, q="' OR 1=1 --") == []
    assert titles(world, q='"; DROP TABLE tasks; --') == []
    assert len(titles(world)) == 5  # still all there


@pytest.mark.xfail(strict=True, reason="Possible bug F5: % and _ in the search text act as wildcards")
@pytest.mark.parametrize("text, expected", [
    ("%", []),
    ("_", ["file_name check"]),
    ("file_name", ["file_name check"]),
])
def test_search_special_characters_are_matched_literally(world, text, expected):
    me = world["me"]
    extra = me.ok(me.post(f"/projects/{world['project']}/tasks", {"title": "filexname"}))
    try:
        assert titles(world, q=text) == expected
    finally:
        me.ok(me.delete(f"/tasks/{extra['id']}"), 200, 204)


# ---------- filters ----------

@pytest.mark.parametrize("query, expected", [
    ("done = false", ["Buy milk", "Pay rent", "Read notes", "file_name check"]),
    ("done = true", ["Call mom about MILK"]),
    ("priority >= 4", ["Call mom about MILK", "Pay rent"]),
    ("priority >= 4 && done = false", ["Pay rent"]),
    ("priority = 1 || priority = 5", ["Buy milk", "Call mom about MILK"]),
    ("(priority = 1 || priority = 5) && done = false", ["Buy milk"]),
    ("priority in 1, 5", ["Buy milk", "Call mom about MILK"]),
    ("title like %rent%", ["Pay rent"]),
    ("due_date < now+7d", ["Buy milk"]),
    ("due_date > now+7d", ["Pay rent"]),
])
def test_filter(world, query, expected):
    assert titles(world, filter=query) == expected


def test_filter_by_label_id(world):
    assert titles(world, filter=f"labels in {world['label']}") == ["Pay rent"]


def test_include_nulls_adds_tasks_without_the_field(world):
    without = titles(world, filter="due_date < now+7d")
    with_nulls = titles(world, filter="due_date < now+7d", filter_include_nulls="true")
    assert without == ["Buy milk"]
    assert with_nulls == ["Buy milk", "Call mom about MILK", "Read notes", "file_name check"]


@pytest.mark.parametrize("query, code", [
    ("priority >>= 4", 4019),
    ("nosuchfield = 3", 4016),
])
def test_broken_filter_gets_a_clear_400(world, query, code):
    r = world["me"].get("/tasks", params={"filter": query})
    assert r.status_code == 400
    assert r.json()["code"] == code


# ---------- sorting and pages ----------

def test_sort_by_priority_descending(world):
    me = world["me"]
    items = me.ok(me.get("/tasks", params={"sort_by": "priority", "order_by": "desc"}))["items"]
    priorities = [t["priority"] for t in items]
    assert priorities == sorted(priorities, reverse=True)
    assert items[0]["title"] == "Call mom about MILK"


def test_pages_cover_every_task_once(world):
    me = world["me"]
    first = me.ok(me.get("/tasks", params={"per_page": 2, "page": 1}))
    assert (first["total"], first["per_page"], first["total_pages"]) == (5, 2, 3)
    seen = []
    for page in range(1, 4):
        seen += [t["id"] for t in me.ok(me.get("/tasks", params={"per_page": 2, "page": page}))["items"]]
    assert sorted(seen) == sorted(t["id"] for t in world["tasks"].values())


# ---------- saved filters ----------

def test_saved_filter_shows_up_as_a_project_with_the_right_tasks(world):
    me = world["me"]
    saved = me.ok(me.post("/filters", {"title": "Urgent open", "filters": {"filter": "priority >= 4 && done = false"}}), 201)
    project = next(p for p in me.ok(me.get("/projects"))["items"] if p["title"] == "Urgent open")
    assert project["id"] < 0  # saved filters are pseudo-projects with negative ids
    view = project["views"][0]["id"]
    tasks = me.ok(me.get(f"/projects/{project['id']}/views/{view}/tasks"))["items"]
    assert [t["title"] for t in tasks] == ["Pay rent"]
    assert world["stranger"].get(f"/filters/{saved['id']}").status_code == 403


def test_saved_filter_with_a_broken_query_is_refused(world):
    me = world["me"]
    r = me.post("/filters", {"title": "Broken", "filters": {"filter": "priority >>= 4"}})
    assert r.status_code == 400
    assert "Broken" not in [p["title"] for p in me.ok(me.get("/projects"))["items"]]
