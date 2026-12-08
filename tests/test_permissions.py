"""Who can do what in a shared project.

Expected results come from the Vikunja help page "Permissions" (vikunja.io/help/permissions):
read = view everything, change nothing; read & write = also create, update and delete tasks and change the
project's content; admin = also manage sharing and delete the project. The same levels apply to users,
teams and link shares. Every refused change is also checked for having no effect.
"""
import pytest

from tests.vikunja import Api, link_share_user, new_user

READ, WRITE, ADMIN = 0, 1, 2
LEVEL = {"read": READ, "write": WRITE, "admin": ADMIN}
REFUSED = (401, 403, 404)


@pytest.fixture(scope="module")
def people():
    owner = new_user()
    users = {lvl: new_user() for lvl in LEVEL}
    team_members = {lvl: new_user() for lvl in LEVEL}
    teams = {}
    for lvl, member in team_members.items():
        team = owner.ok(owner.post("/teams", {"name": f"team {lvl}"}))
        owner.ok(owner.post(f"/teams/{team['id']}/members", {"username": member.name}))
        teams[lvl] = team["id"]
    return {"owner": owner, "stranger": new_user(), "users": users, "team_members": team_members, "teams": teams}


@pytest.fixture
def world(people):
    """A fresh project with one task, shared at every level by user, by team and by link."""
    o = people["owner"]
    p = o.ok(o.post("/projects", {"title": "Shared project"}))["id"]
    t = o.ok(o.post(f"/projects/{p}/tasks", {"title": "Original"}))["id"]
    who = {"stranger": people["stranger"]}
    for lvl, perm in LEVEL.items():
        o.ok(o.post(f"/projects/{p}/users", {"username": people["users"][lvl].name, "permission": perm}))
        o.ok(o.post(f"/projects/{p}/teams", {"team_id": people["teams"][lvl], "permission": perm}))
        who[f"user {lvl}"] = people["users"][lvl]
        who[f"team {lvl}"] = people["team_members"][lvl]
        who[f"link {lvl}"] = link_share_user(o, p, perm)
    return o, p, t, who


def title(o, t):
    return o.ok(o.get(f"/tasks/{t}"))["title"]


# action -> (lowest level allowed, function(actor, owner, project, task) -> response, check that a refusal changed nothing)
ACTIONS = {
    "see project": (READ, lambda a, o, p, t: a.get(f"/projects/{p}"), None),
    "see task": (READ, lambda a, o, p, t: a.get(f"/tasks/{t}"), None),
    "list tasks": (READ, lambda a, o, p, t: a.get(f"/projects/{p}/tasks"), None),
    "create task": (WRITE, lambda a, o, p, t: a.post(f"/projects/{p}/tasks", {"title": "New"}),
                    lambda o, p, t: [x["title"] for x in o.ok(o.get(f"/projects/{p}/tasks"))["items"]] == ["Original"]),
    "change task": (WRITE, lambda a, o, p, t: a.merge(f"/tasks/{t}", {"title": "Changed"}),
                    lambda o, p, t: title(o, t) == "Original"),
    "delete task": (WRITE, lambda a, o, p, t: a.delete(f"/tasks/{t}"),
                    lambda o, p, t: title(o, t) == "Original"),
    "add comment": (WRITE, lambda a, o, p, t: a.post(f"/tasks/{t}/comments", {"comment": "hello"}),
                    lambda o, p, t: o.ok(o.get(f"/tasks/{t}/comments"))["total"] == 0),
    "rename project": (WRITE, lambda a, o, p, t: a.merge(f"/projects/{p}", {"title": "Renamed"}),
                       lambda o, p, t: o.ok(o.get(f"/projects/{p}"))["title"] == "Shared project"),
    "share with a user": (ADMIN, lambda a, o, p, t: a.post(f"/projects/{p}/users", {"username": new_user().name, "permission": ADMIN}),
                          lambda o, p, t: o.ok(o.get(f"/projects/{p}/users"))["total"] == 3),
    "create link share": (ADMIN, lambda a, o, p, t: a.post(f"/projects/{p}/shares", {"permission": ADMIN}),
                          lambda o, p, t: o.ok(o.get(f"/projects/{p}/shares"))["total"] == 3),
    "delete project": (ADMIN, lambda a, o, p, t: a.delete(f"/projects/{p}"),
                       lambda o, p, t: o.get(f"/projects/{p}").status_code == 200),
    "erase task for good": (ADMIN, lambda a, o, p, t: (o.ok(o.delete(f"/tasks/{t}"), 200, 204), a.delete(f"/tasks/{t}/permanent"))[1],
                            lambda o, p, t: o.post(f"/tasks/{t}/restore").status_code in (200, 201)),
}
# The help page says link shares get the same levels as users and teams, but the code refuses these on purpose
# (pkg/models/project_users_permissions.go, link_sharing_permissions.go, tasks_permissions.go in v2.8.0). See docs/findings.md F2.
DOC_GAP = "Docs say link shares get the same levels; v2.8.0 code refuses this for link shares on purpose (findings F2)"
LINK_ADMIN_LIMITS = {"share with a user": DOC_GAP, "create link share": DOC_GAP, "erase task for good": DOC_GAP}
ACTORS = ["stranger"] + [f"{kind} {lvl}" for kind in ("user", "team", "link") for lvl in LEVEL]


def allowed(actor, need):
    return actor != "stranger" and LEVEL[actor.split()[1]] >= need


@pytest.mark.parametrize("actor", ACTORS)
@pytest.mark.parametrize("action", ACTIONS)
def test_permission(world, action, actor, request):
    if actor == "link admin" and action in LINK_ADMIN_LIMITS:
        request.applymarker(pytest.mark.xfail(strict=True, reason=LINK_ADMIN_LIMITS[action]))
    o, p, t, who = world
    need, do, unchanged = ACTIONS[action]
    r = do(who[actor], o, p, t)
    if allowed(actor, need):
        assert r.status_code in (200, 201, 204), f"{actor} should be able to {action}: {r.status_code} {r.text[:200]}"
    else:
        assert r.status_code in REFUSED, f"{actor} should NOT be able to {action}: {r.status_code} {r.text[:200]}"
        if unchanged:
            assert unchanged(o, p, t), f"{actor}: {action} was refused ({r.status_code}) but something changed"
