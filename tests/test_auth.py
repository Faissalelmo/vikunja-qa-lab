"""Login, registration, password change and API tokens.

Expected results come from the API description shipped with the app (Login, User-change-passwordRequest,
APIToken, /user/sessions) and the help page "Settings" (Password and Email, API Tokens).
"""
import pytest

from tests.vikunja import PASSWORD, Api, link_share_user, new_user

NEW_PASSWORD = "Another-pass-2"


def login(username, password):
    return Api().post("/login", {"username": username, "password": password})


def make_token(owner, permissions=None, expires="2030-01-01T00:00:00Z"):
    r = owner.post("/tokens", {"title": "test", "expires_at": expires,
                               "permissions": permissions or {"tasks": ["read_all"]}})
    return owner.ok(r, 201)


# ---------- login and registration ----------

def test_wrong_password_and_unknown_user_get_the_same_answer():
    """An attacker must not learn which usernames exist."""
    u = new_user()
    wrong = login(u.name, "Wrong-pass-9")
    unknown = login("nobody_" + u.name, "Wrong-pass-9")
    assert wrong.status_code == unknown.status_code == 403
    assert wrong.json()["detail"] == unknown.json()["detail"]


@pytest.mark.parametrize("token", [None, "abc.def.ghi", "tk_0000000000000000000000000000000000000000"])
def test_missing_or_fake_token_is_refused(token):
    assert Api(token).get("/tasks").status_code == 401


def test_username_cannot_be_registered_twice():
    u = new_user()
    r = Api().post("/register", {"username": u.name, "email": "other_" + u.name + "@example.com", "password": PASSWORD})
    assert r.status_code == 400


def test_registration_needs_a_password_of_8_characters():
    name = "short_" + new_user().name
    r = Api().post("/register", {"username": name, "email": name + "@example.com", "password": "Short-1"})
    assert r.status_code == 422
    assert login(name, "Short-1").status_code == 403


# ---------- password change ----------

def test_password_change_needs_the_current_password():
    u = new_user()
    assert u.post("/user/password", {"old_password": "Wrong-old-1", "new_password": NEW_PASSWORD}).status_code == 403
    assert login(u.name, PASSWORD).status_code == 200
    assert login(u.name, NEW_PASSWORD).status_code == 403


def test_password_change_ends_old_sessions_and_old_password():
    u = new_user()
    old_session = Api(u.token)
    u.ok(u.post("/user/password", {"old_password": PASSWORD, "new_password": NEW_PASSWORD}))
    assert old_session.get("/user").status_code == 401
    assert login(u.name, PASSWORD).status_code == 403
    assert login(u.name, NEW_PASSWORD).status_code == 200


@pytest.mark.parametrize("password, accepted", [
    ("a" * 7, False),
    ("a" * 8, True),
    ("a" * 72, True),
    ("a" * 73, False),
    ("é" * 36, True),   # 72 bytes
    ("é" * 40, False),  # 40 characters but 80 bytes: the limit is in bytes
], ids=["7 chars", "8 chars", "72 chars", "73 chars", "72 bytes accented", "80 bytes accented"])
def test_new_password_length_limits(password, accepted):
    u = new_user()
    r = u.post("/user/password", {"old_password": PASSWORD, "new_password": password})
    assert (r.status_code == 200) is accepted, r.text[:200]
    assert (login(u.name, password).status_code == 200) is accepted


# ---------- API tokens ----------

def test_token_value_is_shown_once_only():
    u = new_user()
    created = make_token(u)
    assert created["token"].startswith("tk_")
    listed = u.ok(u.get("/tokens"))["items"]
    assert [t["id"] for t in listed] == [created["id"]]
    assert "token" not in listed[0]


def test_token_can_only_do_what_its_permissions_allow():
    u = new_user()
    project = u.ok(u.post("/projects", {"title": "Mine"}))["id"]
    u.ok(u.post(f"/projects/{project}/tasks", {"title": "Mine"}))
    t = Api(make_token(u, {"tasks": ["read_all"]})["token"])
    assert [x["title"] for x in t.ok(t.get("/tasks"))["items"]] == ["Mine"]
    assert t.get("/projects").status_code == 401
    assert t.post("/projects", {"title": "Not allowed"}).status_code == 401
    assert "Not allowed" not in [p["title"] for p in u.ok(u.get("/projects"))["items"]]


def test_token_sees_only_its_owners_tasks():
    owner, stranger = new_user(), new_user()
    p = stranger.ok(stranger.post("/projects", {"title": "Private"}))["id"]
    secret = stranger.ok(stranger.post(f"/projects/{p}/tasks", {"title": "Secret"}))
    t = Api(make_token(owner, {"tasks": ["read_all", "read_one"]})["token"])
    assert t.ok(t.get("/tasks"))["items"] == []
    assert t.get(f"/tasks/{secret['id']}").status_code in (403, 404)


def test_expired_token_is_refused():
    u = new_user()
    t = Api(make_token(u, expires="2020-01-01T00:00:00Z")["token"])
    assert t.get("/tasks").status_code == 401


def test_deleted_token_stops_working():
    u = new_user()
    created = make_token(u)
    t = Api(created["token"])
    assert t.get("/tasks").status_code == 200
    assert u.delete(f"/tokens/{created['id']}").status_code in (200, 204)
    assert t.get("/tasks").status_code == 401


def test_nobody_else_can_delete_my_token():
    u, stranger = new_user(), new_user()
    created = make_token(u)
    assert stranger.delete(f"/tokens/{created['id']}").status_code in (403, 404)
    assert Api(created["token"]).get("/tasks").status_code == 200


def test_api_token_keeps_working_after_password_change():
    """Records today's behaviour (question Q1 in docs/findings.md): the help page does not say.
    Sessions end on a password change; API tokens do not. Delete tokens by hand after a leak."""
    u = new_user()
    t = Api(make_token(u)["token"])
    u.ok(u.post("/user/password", {"old_password": PASSWORD, "new_password": NEW_PASSWORD}))
    assert t.get("/tasks").status_code == 200


def test_link_share_cannot_see_sessions_or_make_tokens():
    owner = new_user()
    project = owner.ok(owner.post("/projects", {"title": "Shared"}))["id"]
    share = link_share_user(owner, project, 2)
    assert share.get("/user/sessions").status_code == 403
    assert share.get("/tokens").status_code == 403
    assert share.post("/tokens", {"title": "x", "expires_at": "2030-01-01T00:00:00Z",
                                  "permissions": {"tasks": ["read_all"]}}).status_code == 403
