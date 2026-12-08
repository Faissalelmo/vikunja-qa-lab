"""Phase 8: test ideas suggested by a separate AI that saw only the API description and the public docs,
not our tests (docs/ai_suggested_tests.md). These are the ideas our own tests did not cover yet.
Each test names its idea (S04 ...). Expected results are quoted from the API description of v2.8.0.
"""
import base64
import json

import httpx
import pytest
from playwright.sync_api import expect

from tests.vikunja import PASSWORD, URL, Api, new_user

READ, WRITE, ADMIN = 0, 1, 2


def project_with_task(owner, title="AI project"):
    p = owner.ok(owner.post("/projects", {"title": title}))
    t = owner.ok(owner.post(f"/projects/{p['id']}/tasks", {"title": "Task"}))
    return p["id"], t["id"]


# ---------- access that should end (S04, S06) ----------

def test_s04_removing_a_user_share_ends_access_at_once():
    """DELETE /projects/{project}/users/{user}: "Revokes a user's direct access to the project"."""
    owner, member = new_user(), new_user()
    p, t = project_with_task(owner)
    owner.ok(owner.post(f"/projects/{p}/users", {"username": member.name, "permission": WRITE}))
    assert member.get(f"/tasks/{t}").status_code == 200
    owner.ok(owner.delete(f"/projects/{p}/users/{member.name}"), 200, 204)
    assert member.get(f"/tasks/{t}").status_code in (403, 404)  # same login key as before
    assert member.merge(f"/tasks/{t}", {"title": "Changed after removal"}).status_code in (403, 404)


def test_s04_leaving_a_team_ends_the_access_the_team_gave():
    """DELETE /teams/{team}/members/{user}: "Removes a user from a team, revoking the access the team granted them"."""
    owner, member = new_user(), new_user()
    p, t = project_with_task(owner)
    team = owner.ok(owner.post("/teams", {"name": "AI team"}))
    owner.ok(owner.post(f"/teams/{team['id']}/members", {"username": member.name}))
    owner.ok(owner.post(f"/projects/{p}/teams", {"team_id": team["id"], "permission": WRITE}))
    assert member.get(f"/tasks/{t}").status_code == 200
    owner.ok(owner.delete(f"/teams/{team['id']}/members/{member.name}"), 200, 204)
    assert member.get(f"/tasks/{t}").status_code in (403, 404)


def test_s06_deleting_a_link_share_stops_its_login_keys():
    """Help page "Sharing and teams": deleting a link share immediately revokes access."""
    owner = new_user()
    p, t = project_with_task(owner)
    share = owner.ok(owner.post(f"/projects/{p}/shares", {"permission": READ}))
    visitor = Api(Api().ok(Api().post(f"/shares/{share['hash']}/auth", {}))["token"])
    assert visitor.get(f"/tasks/{t}").status_code == 200
    owner.ok(owner.delete(f"/projects/{p}/shares/{share['id']}"), 200, 204)
    assert visitor.get(f"/tasks/{t}").status_code in (401, 403, 404)


# ---------- link share password (S07) ----------

def test_s07_password_protected_link_share_needs_the_right_password():
    """POST /shares/{share}/auth: exchanges the hash "(and password, for password-protected shares)" for a token.
    POST /projects/{project}/shares: the password is write-only and cannot be read back."""
    owner = new_user()
    p, _ = project_with_task(owner)
    share = owner.ok(owner.post(f"/projects/{p}/shares", {"permission": READ, "password": "Share-pass-1"}))
    listed = owner.ok(owner.get(f"/projects/{p}/shares"))["items"]
    assert all(not s.get("password") for s in listed)
    a = Api()
    assert a.post(f"/shares/{share['hash']}/auth", {}).status_code == 412  # "requires a password"
    assert a.post(f"/shares/{share['hash']}/auth", {"password": "Wrong-pass-1"}).status_code == 403
    assert a.post(f"/shares/{share['hash']}/auth", {"password": "Share-pass-1"}).status_code == 200


# ---------- sessions (S09, S10) ----------

def refresh_token(client):
    """The refresh token value (the app sets the same cookie for the v1 and the v2 address)."""
    return next(c.value for c in client.cookies.jar if c.name == "vikunja_refresh_token")


def refresh_with(token):
    """Ask for a new login key with a given refresh token, as a browser holding that cookie would."""
    return httpx.post(URL + "/api/v2/user/token/refresh", headers={"Cookie": f"vikunja_refresh_token={token}"})


def browser_like_login(user):
    """A client that keeps cookies, like the website: the refresh token travels in an HttpOnly cookie."""
    c = httpx.Client(base_url=URL + "/api/v2", timeout=15)
    r = c.post("/login", json={"username": user.name, "password": PASSWORD, "long_token": True})
    assert r.status_code == 200, r.text
    return c, r.json()["token"]


def test_s09_old_refresh_token_stops_working_after_use():
    """POST /user/token/refresh: "The refresh token is rotated on every call, so the previous one stops working"."""
    user = new_user()
    c, _ = browser_like_login(user)
    old = refresh_token(c)
    assert refresh_with(old).status_code == 200  # first use: fine, gives a new refresh token
    assert refresh_with(old).status_code in (401, 403)  # second use of the old one: refused


def test_s10_logout_ends_the_session_on_the_server():
    """POST /logout: "Destroys the current session server-side and clears the refresh-token cookie"."""
    user = new_user()
    c, token = browser_like_login(user)
    kept = refresh_token(c)
    assert c.post("/logout", headers={"Authorization": "Bearer " + token}).status_code == 200
    assert refresh_with(kept).status_code in (401, 403)  # a copy of the cookie kept before logout
    sessions = user.ok(user.get("/user/sessions"))["items"]  # seen from the user's other session
    sid = json.loads(base64.urlsafe_b64decode(token.split(".")[1] + "==")).get("sid")
    assert sid not in [s.get("id") for s in sessions]


# ---------- bulk changes (S22, S23) ----------

def test_s23_bulk_change_is_refused_whole_if_one_task_is_not_writable():
    """PUT /tasks/bulk: "if write is missing on even one, the whole request is rejected and nothing is changed"."""
    owner, member = new_user(), new_user()
    mine = project_with_task(member, "Mine")
    theirs = project_with_task(owner, "Theirs")
    owner.ok(owner.post(f"/projects/{theirs[0]}/users", {"username": member.name, "permission": READ}))
    r = member.put("/tasks/bulk", {"task_ids": [mine[1], theirs[1]], "fields": ["priority"], "values": {"priority": 5}})
    assert r.status_code in (403, 404), r.text
    assert member.ok(member.get(f"/tasks/{mine[1]}"))["priority"] == 0  # nothing changed, also not my own task
    assert owner.ok(owner.get(f"/tasks/{theirs[1]}"))["priority"] == 0
    # control: the same change on my own task alone works, so the refusal came from the other task
    member.ok(member.put("/tasks/bulk", {"task_ids": [mine[1]], "fields": ["priority"], "values": {"priority": 5}}))
    assert member.ok(member.get(f"/tasks/{mine[1]}"))["priority"] == 5


def test_s22_bulk_create_with_one_bad_task_creates_none():
    """POST /projects/{project}/tasks/bulk: "if any task is invalid, none are created and the error names the failing index"."""
    owner = new_user()
    p = owner.ok(owner.post("/projects", {"title": "Bulk"}))["id"]
    r = owner.post(f"/projects/{p}/tasks/bulk", {"tasks": [{"title": "Good 1"}, {"title": ""}, {"title": "Good 3"}]})
    assert r.status_code == 422, r.text
    assert [e["location"] for e in r.json()["errors"]] == ["body.tasks[1].title"]  # names the failing index
    view = next(v["id"] for v in owner.ok(owner.get(f"/projects/{p}/views"))["items"] if v["view_kind"] == "list")
    assert owner.ok(owner.get(f"/projects/{p}/views/{view}/tasks"))["items"] == []


def test_s22_bulk_create_refuses_more_than_100_tasks():
    """POST /projects/{project}/tasks/bulk: "Creates up to 100 tasks"."""
    owner = new_user()
    p = owner.ok(owner.post("/projects", {"title": "Bulk 101"}))["id"]
    r = owner.post(f"/projects/{p}/tasks/bulk", {"tasks": [{"title": f"T{i}"} for i in range(101)]})
    assert r.status_code == 422, r.status_code


# ---------- trash of other people (S19) ----------

def test_s19_empty_trash_keeps_others_deletions_when_asked_and_never_touches_other_projects():
    """DELETE /tasks/deleted: deletes for good in "projects the user is admin of. Tasks other users deleted are
    included unless include_others is false"."""
    admin, writer = new_user(), new_user()
    p, by_writer = project_with_task(admin, "Shared trash")
    admin.ok(admin.post(f"/projects/{p}/users", {"username": writer.name, "permission": WRITE}))
    writer.ok(writer.delete(f"/tasks/{by_writer}"), 200, 204)
    elsewhere_p, elsewhere_t = project_with_task(writer, "Writer's own")  # admin has no access here
    writer.ok(writer.delete(f"/tasks/{elsewhere_t}"), 200, 204)

    admin.ok(admin.delete("/tasks/deleted", params={"include_others": "false"}), 200, 204)
    assert by_writer in [t["id"] for t in admin.ok(admin.get("/tasks/deleted"))["items"]]
    admin.ok(admin.delete("/tasks/deleted"), 200, 204)
    assert by_writer not in [t["id"] for t in admin.ok(admin.get("/tasks/deleted"))["items"]]
    assert elsewhere_t in [t["id"] for t in writer.ok(writer.get("/tasks/deleted"))["items"]]


# ---------- board (S27, S37) ----------

def board(owner, project):
    view = next(v for v in owner.ok(owner.get(f"/projects/{project}/views"))["items"] if v["view_kind"] == "kanban")
    buckets = owner.ok(owner.get(f"/projects/{project}/views/{view['id']}/buckets"))
    buckets = buckets["items"] if isinstance(buckets, dict) else buckets
    return view, {b["title"]: b for b in buckets}


def move(owner, project, view, bucket, task):
    return owner.put(f"/projects/{project}/views/{view}/buckets/{bucket}/tasks", {"task_id": task})


def test_s37_full_bucket_refuses_another_task():
    """PUT .../buckets/{bucket}/tasks: "Moving a task into a bucket that is already at its task limit is rejected with 412"."""
    owner = new_user()
    p, t1 = project_with_task(owner, "Limits")
    t2 = owner.ok(owner.post(f"/projects/{p}/tasks", {"title": "Second"}))["id"]
    view, buckets = board(owner, p)
    doing = buckets["Doing"]
    owner.ok(owner.put(f"/projects/{p}/views/{view['id']}/buckets/{doing['id']}", {**doing, "limit": 1}))
    owner.ok(move(owner, p, view["id"], doing["id"], t1))
    assert move(owner, p, view["id"], doing["id"], t2).status_code == 412


def test_s27_repeating_task_moved_to_done_comes_back_open_with_new_dates():
    """PUT .../buckets/{bucket}/tasks: "a repeating task moved into the done bucket is reopened and routed back to the
    default bucket instead"."""
    owner = new_user()
    p = owner.ok(owner.post("/projects", {"title": "Repeat board"}))["id"]
    t = owner.ok(owner.post(f"/projects/{p}/tasks", {"title": "Weekly", "due_date": "2027-03-01T09:00:00Z",
                                                     "repeat_after": 7 * 86400}))
    view, buckets = board(owner, p)
    done_bucket = view.get("done_bucket_id") or buckets["Done"]["id"]
    owner.ok(move(owner, p, view["id"], done_bucket, t["id"]))
    after = owner.ok(owner.get(f"/tasks/{t['id']}"))
    assert after["done"] is False
    assert after["due_date"].startswith("2027-03-08")


# ---------- filter default (S31, finding F8) ----------

@pytest.fixture
def browser_context_args(browser_context_args):
    # English in every engine: without it WebKit follows the computer's language (French here).
    return {**browser_context_args, "viewport": {"width": 1400, "height": 950}, "locale": "en-US"}

@pytest.mark.xfail(strict=True, reason="Docs differ from the app F8: the help page says 'Include Tasks which don't have a "
                                       "value set' is on by default; in the website it starts off")
def test_s31_filter_option_for_tasks_without_a_value_starts_on(page):
    """Help page vikunja.io/help/filters: "'Include Tasks which don't have a value set' is on by default".
    (The API reference says filter_include_nulls defaults to false; the website matches the API, not the help page.)"""
    user = new_user()
    p = user.ok(user.post("/projects", {"title": "Filter default"}))
    page.goto(URL + "/login")
    page.evaluate("t => localStorage.setItem('token', t)", user.token)
    page.goto(URL + f"/projects/{p['id']}")
    page.get_by_role("button", name="Filters").click()
    box = page.get_by_label("Include Tasks which don't have a value set")
    expect(box).to_be_visible()
    assert box.is_checked()
