"""Tasks, repeating dates, trash and parallel writes.

Expected results come from the Vikunja help pages (vikunja.io/help): "Dates & Reminders" (repeating tasks),
"Tasks" (duplicate, assignees, priority), "Trash" (who can do what, restore rules) and the API description.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest

from tests.vikunja import new_user

DAY = 86400


def iso(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


@pytest.fixture(scope="module")
def me():
    return new_user()


@pytest.fixture
def project(me):
    return me.ok(me.post("/projects", {"title": "Tasks"}))["id"]


def task(me, project, **fields):
    return me.ok(me.post(f"/projects/{project}/tasks", {"title": "T", **fields}))


def done(me, t):
    return me.ok(me.merge(f"/tasks/{t['id']}", {"done": True}))


# ---------- repeating tasks (help: Dates & Reminders) ----------

def test_default_repeat_moves_due_date_by_interval_and_keeps_task_open(me, project):
    t = done(me, task(me, project, due_date="2027-03-01T09:00:00Z", repeat_after=DAY))
    assert (t["done"], t["due_date"]) == (False, "2027-03-02T09:00:00Z")


def test_default_repeat_moves_start_end_and_reminders_too(me, project):
    t = task(me, project, due_date="2027-03-08T09:00:00Z", start_date="2027-03-01T09:00:00Z",
             end_date="2027-03-05T09:00:00Z", reminders=[{"reminder": "2027-03-07T09:00:00Z"}], repeat_after=7 * DAY)
    t = done(me, t)
    assert (t["due_date"], t["start_date"], t["end_date"]) == ("2027-03-15T09:00:00Z", "2027-03-08T09:00:00Z", "2027-03-12T09:00:00Z")
    assert [r["reminder"] for r in t["reminders"]] == ["2027-03-14T09:00:00Z"]


@pytest.mark.parametrize("due, after", [
    ("2027-03-15T09:00:00Z", "2027-04-15T09:00:00Z"),
    ("2027-01-31T09:00:00Z", "2027-02-28T09:00:00Z"),   # shorter month: last day of that month
    ("2028-01-31T09:00:00Z", "2028-02-29T09:00:00Z"),   # leap year
    ("2027-12-15T09:00:00Z", "2028-01-15T09:00:00Z"),   # year change
])
def test_monthly_repeat_same_day_or_last_day_of_shorter_month(me, project, due, after):
    assert done(me, task(me, project, due_date=due, repeat_mode=1))["due_date"] == after


def test_monthly_repeat_ignores_the_interval(me, project):
    t = done(me, task(me, project, due_date="2027-03-15T09:00:00Z", repeat_mode=1, repeat_after=3 * DAY))
    assert t["due_date"] == "2027-04-15T09:00:00Z"


def test_repeat_from_completion_date_counts_from_now(me, project):
    t = done(me, task(me, project, due_date="2026-01-01T09:00:00Z", repeat_mode=2, repeat_after=3 * DAY))
    expected = datetime.now(timezone.utc) + timedelta(days=3)
    assert abs(iso(t["due_date"]) - expected) < timedelta(minutes=5), t["due_date"]


def test_repeat_unchecks_the_checklist(me, project):
    desc = '<ul data-type="taskList"><li data-checked="true" data-type="taskItem"><p>step</p></li></ul>'
    t = done(me, task(me, project, due_date="2027-03-01T09:00:00Z", repeat_after=DAY, description=desc))
    assert 'data-checked="true"' not in t["description"] and 'data-checked="false"' in t["description"], t["description"]


def test_task_without_repeat_is_simply_done(me, project):
    assert done(me, task(me, project, due_date="2027-03-01T09:00:00Z"))["done"] is True


# ---------- changing a task ----------

def test_changing_one_field_keeps_the_others(me, project):
    t = task(me, project, title="Keep me", description="desc", priority=2)
    me.ok(me.merge(f"/tasks/{t['id']}", {"priority": 4}))
    after = me.ok(me.get(f"/tasks/{t['id']}"))
    assert (after["title"], after["description"], after["priority"]) == ("Keep me", "desc", 4)


def test_empty_title_is_refused(me, project):
    r = me.post(f"/projects/{project}/tasks", {"title": ""})
    assert r.status_code in (400, 412, 422), r.text


@pytest.mark.xfail(strict=True, reason="Question F4: the API sets no range for priority, the website offers 0 (Unset) to 5 (Do Now)")
@pytest.mark.parametrize("priority", [-1, 6])
def test_priority_outside_unset_to_do_now_is_refused(me, project, priority):
    r = me.post(f"/projects/{project}/tasks", {"title": "P", "priority": priority})
    assert r.status_code in (400, 412, 422), f"priority {priority} accepted: {r.text[:200]}"


@pytest.mark.xfail(strict=True, reason="Question F7: a change that changes nothing gets 304 with an empty body; the API description lists only 200")
@pytest.mark.parametrize("same", [{"priority": 2}, {"title": "Same"}])
def test_change_to_the_same_value_answers_200_with_the_task(me, project, same):
    t = task(me, project, title="Same", priority=2)
    r = me.merge(f"/tasks/{t['id']}", same)
    assert r.status_code == 200, f"{r.status_code}, body {r.text[:100]!r}"
    assert r.json()["id"] == t["id"]


def test_duplicate_copies_fields_but_not_comments_and_links_to_original(me, project):
    t = task(me, project, title="Original", description="d", priority=3, due_date="2027-05-01T09:00:00Z", repeat_after=DAY)
    me.ok(me.post(f"/tasks/{t['id']}/comments", {"comment": "c"}))
    copy = me.ok(me.post(f"/tasks/{t['id']}/duplicate"))["duplicated_task"]
    assert copy["id"] != t["id"] and copy["project_id"] == project
    assert [copy[k] for k in ("title", "description", "priority", "due_date", "repeat_after")] == ["Original", "d", 3, "2027-05-01T09:00:00Z", DAY]
    assert me.ok(me.get(f"/tasks/{copy['id']}/comments"))["total"] == 0
    related = me.ok(me.get(f"/tasks/{copy['id']}"))["related_tasks"] or {}
    assert t["id"] in [x["id"] for x in related.get("copiedfrom", [])], related


def test_only_users_with_access_can_be_assigned(me, project):
    t = task(me, project)
    stranger = new_user()
    r = me.post(f"/tasks/{t['id']}/assignees", {"user_id": stranger.ok(stranger.get("/user"))["id"]})
    assert r.status_code in (400, 403, 404, 412, 422), r.text[:200]
    assert me.ok(me.get(f"/tasks/{t['id']}"))["assignees"] in (None, [])


# ---------- trash (help: Trash) ----------

def test_deleted_task_goes_to_trash_and_restore_brings_it_back(me, project):
    t = task(me, project, title="Bin me")
    me.ok(me.delete(f"/tasks/{t['id']}"), 200, 204)
    assert me.get(f"/projects/{project}/tasks").json()["items"] == []
    assert t["id"] in [x["id"] for x in me.ok(me.get("/tasks/deleted"))["items"]]
    me.ok(me.post(f"/tasks/{t['id']}/restore"))
    assert [x["title"] for x in me.ok(me.get(f"/projects/{project}/tasks"))["items"]] == ["Bin me"]


@pytest.mark.parametrize("level, sees", [(0, False), (1, True)])
def test_trash_shows_tasks_only_from_read_and_write(me, project, level, sees):
    t = task(me, project)
    other = new_user()
    me.ok(me.post(f"/projects/{project}/users", {"username": other.name, "permission": level}))
    me.ok(me.delete(f"/tasks/{t['id']}"), 200, 204)
    ids = [x["id"] for x in other.ok(other.get("/tasks/deleted"))["items"]]
    assert (t["id"] in ids) == sees


def test_restoring_a_project_brings_back_its_tasks(me, project):
    task(me, project, title="Inside")
    me.ok(me.delete(f"/projects/{project}"), 200, 204)
    assert me.get(f"/projects/{project}").status_code != 200
    me.ok(me.post(f"/projects/{project}/restore"))
    assert [x["title"] for x in me.ok(me.get(f"/projects/{project}/tasks"))["items"]] == ["Inside"]


def test_task_deleted_on_its_own_stays_in_trash_after_project_restore(me, project):
    task(me, project, title="Kept")
    alone = task(me, project, title="Deleted alone")
    me.ok(me.delete(f"/tasks/{alone['id']}"), 200, 204)
    me.ok(me.delete(f"/projects/{project}"), 200, 204)
    me.ok(me.post(f"/projects/{project}/restore"))
    assert [x["title"] for x in me.ok(me.get(f"/projects/{project}/tasks"))["items"]] == ["Kept"]
    assert alone["id"] in [x["id"] for x in me.ok(me.get("/tasks/deleted"))["items"]]


def test_cannot_restore_a_task_while_its_project_is_archived(me, project):
    t = task(me, project)
    me.ok(me.delete(f"/tasks/{t['id']}"), 200, 204)
    me.ok(me.merge(f"/projects/{project}", {"is_archived": True}))
    r = me.post(f"/tasks/{t['id']}/restore")
    assert r.status_code >= 400, r.text[:200]


def test_erase_for_good_removes_the_task_and_its_comments(me, project):
    t = task(me, project)
    me.ok(me.post(f"/tasks/{t['id']}/comments", {"comment": "c"}))
    me.ok(me.delete(f"/tasks/{t['id']}"), 200, 204)
    me.ok(me.delete(f"/tasks/{t['id']}/permanent"), 200, 204)
    assert me.get(f"/tasks/{t['id']}").status_code == 404
    assert me.post(f"/tasks/{t['id']}/restore").status_code >= 400


# ---------- many requests at once ----------

def create_twenty_at_once(me, project):
    def make(i):
        return me.post(f"/projects/{project}/tasks", {"title": f"Parallel {i}"})
    with ThreadPoolExecutor(10) as pool:
        codes = [r.status_code for r in pool.map(make, range(20))]
    saved = me.ok(me.get(f"/projects/{project}/tasks", params={"per_page": 50}))["items"]
    return codes, saved


def test_parallel_writes_lose_no_data(me, project):
    codes, saved = create_twenty_at_once(me, project)
    assert codes.count(201) == len(saved), (codes, len(saved))   # every "created" answer is a saved task, nothing extra
    assert set(codes) <= {201, 500}, codes


@pytest.mark.xfail(strict=False, reason="Known limitation F3: on SQLite, /info says concurrent_writes=false and parallel writes fail with 'database is locked'")
def test_parallel_writes_all_succeed(me, project):
    codes, _ = create_twenty_at_once(me, project)
    assert codes == [201] * 20, codes
