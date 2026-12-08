"""Entry check: the app answers and its most important rules hold. Needs start_app.ps1 first."""
import uuid

import httpx
import pytest

URL = "http://127.0.0.1:3456"
PASSWORD = "Secret-pass-1"  # fake users on a local test app


@pytest.fixture
def api():
    with httpx.Client(base_url=URL + "/api/v1", timeout=10) as c:
        yield c


def new_user(api):
    name = "u" + uuid.uuid4().hex[:10]
    r = api.post("/register", json={"username": name, "email": f"{name}@example.com", "password": PASSWORD})
    assert r.status_code == 200, r.text
    r = api.post("/login", json={"username": name, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return name, {"Authorization": "Bearer " + r.json()["token"]}


@pytest.fixture
def owner_task(api):
    _, owner = new_user(api)
    p = api.put("/projects", headers=owner, json={"title": "Project"})
    assert p.status_code == 201, p.text
    t = api.put(f"/projects/{p.json()['id']}/tasks", headers=owner, json={"title": "Task"})
    assert t.status_code == 201, t.text
    return owner, p.json()["id"], t.json()["id"]


def test_expected_version(api):
    assert api.get("/info").json()["version"] == "v2.8.0"


def test_website_opens():
    assert httpx.get(URL + "/").status_code == 200


def test_no_login_is_refused(api):
    assert api.get("/projects").status_code == 401


def test_owner_sees_task(api, owner_task):
    owner, _, task = owner_task
    assert api.get(f"/tasks/{task}", headers=owner).json()["title"] == "Task"


def test_stranger_cannot_see_task(api, owner_task):
    _, stranger = new_user(api)
    assert api.get(f"/tasks/{owner_task[2]}", headers=stranger).status_code == 403


def test_read_only_member_can_read_but_not_change(api, owner_task):
    owner, project, task = owner_task
    name, member = new_user(api)
    assert api.put(f"/projects/{project}/users", headers=owner, json={"username": name, "permission": 0}).status_code == 201
    assert api.get(f"/tasks/{task}", headers=member).status_code == 200
    assert api.post(f"/tasks/{task}", headers=member, json={"title": "changed"}).status_code == 403
    assert api.get(f"/tasks/{task}", headers=owner).json()["title"] == "Task"


def test_empty_project_title_is_refused(api):
    _, owner = new_user(api)
    assert api.put("/projects", headers=owner, json={"title": ""}).status_code == 412
