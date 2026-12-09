"""File attachments: who can upload, download and delete, the size limit, and unsafe file names.

Expected results come from the API description (upload: "Requires write access", download: "Requires read access",
"a file that fails ... is reported in the errors list while the others still succeed"), the help page
"Permissions", and /info (max_file_size: 20MB on our copy).
"""
import os
from pathlib import Path

import pytest

from tests.vikunja import Api, link_share_user, new_user

MB = 1024 * 1024
# The app folder: .app on the laptop (start_app.ps1), .app-ci on GitHub Actions (ci/start_app.sh).
FILES_DIR = Path(__file__).resolve().parent.parent / os.environ.get("VIKUNJA_APP_DIR", ".app") / "data" / "files"


def upload(api, task_id, *files):
    """files: (name, bytes, mime) tuples, sent together under the "files" field."""
    return api.c.post(f"/tasks/{task_id}/attachments", headers=api.h,
                      files=[("files", f) for f in files])


@pytest.fixture(scope="module")
def setup():
    owner, writer, reader, stranger = new_user(), new_user(), new_user(), new_user()
    project = owner.ok(owner.post("/projects", {"title": "Files"}))["id"]
    owner.ok(owner.post(f"/projects/{project}/users", {"username": writer.name, "permission": 1}))
    owner.ok(owner.post(f"/projects/{project}/users", {"username": reader.name, "permission": 0}))
    task = owner.ok(owner.post(f"/projects/{project}/tasks", {"title": "With files"}))["id"]
    actors = {
        "owner": owner, "writer": writer, "reader": reader, "stranger": stranger,
        "link read": link_share_user(owner, project, 0),
        "link write": link_share_user(owner, project, 1),
        "no login": Api(),
    }
    return {"owner": owner, "project": project, "task": task, "actors": actors}


def new_attachment(setup, name="note.txt", data=b"hello world"):
    r = upload(setup["owner"], setup["task"], (name, data, "text/plain"))
    return setup["owner"].ok(r, 201)["success"][0]


def test_upload_and_download_give_back_the_same_bytes(setup):
    owner, task = setup["owner"], setup["task"]
    data = bytes(range(256)) * 100
    att = owner.ok(upload(owner, task, ("data.bin", data, "application/octet-stream")), 201)["success"][0]
    assert (att["file"]["name"], att["file"]["size"]) == ("data.bin", len(data))
    r = owner.get(f"/tasks/{task}/attachments/{att['id']}")
    assert r.status_code == 200 and r.content == data
    assert "attachment" in r.headers["content-disposition"]


# who: (can download, can upload, can delete). Help page "Permissions": read sees, write changes.
WHO = {
    "owner": (True, True, True),
    "writer": (True, True, True),
    "reader": (True, False, False),
    "link read": (True, False, False),
    "link write": (True, True, True),
    "stranger": (False, False, False),
    "no login": (False, False, False),
}


@pytest.mark.parametrize("who", WHO)
def test_who_can_download_upload_and_delete(setup, who):
    can_download, can_upload, can_delete = WHO[who]
    api, task = setup["actors"][who], setup["task"]
    att = new_attachment(setup)
    path = f"/tasks/{task}/attachments/{att['id']}"

    r = api.get(path)
    assert (r.status_code == 200) is can_download, r.status_code
    if not can_download:
        assert r.status_code in (401, 403, 404)

    r = upload(api, task, (f"by {who}.txt", b"x", "text/plain"))
    assert (r.status_code == 201) is can_upload, r.status_code

    r = api.delete(path)
    assert (r.status_code in (200, 204)) is can_delete, r.status_code
    still_there = setup["owner"].get(path).status_code == 200
    assert still_there is not can_delete


def test_attachment_cannot_be_read_through_another_task(setup):
    """Asking for a known attachment id under a task you can read must not return it."""
    att = new_attachment(setup)
    stranger = setup["actors"]["stranger"]
    p = stranger.ok(stranger.post("/projects", {"title": "Mine"}))["id"]
    own_task = stranger.ok(stranger.post(f"/projects/{p}/tasks", {"title": "Mine"}))["id"]
    assert stranger.get(f"/tasks/{own_task}/attachments/{att['id']}").status_code == 404


def test_delete_removes_the_file_from_disk(setup):
    att = new_attachment(setup)
    stored = FILES_DIR / str(att["file"]["id"])
    assert stored.exists()
    setup["owner"].ok(setup["owner"].delete(f"/tasks/{setup['task']}/attachments/{att['id']}"), 200, 204)
    assert not stored.exists()


# ---------- size limit (20 MB on our copy) ----------

def test_file_under_the_limit_is_accepted(setup):
    r = upload(setup["owner"], setup["task"], ("19mb.bin", b"a" * (19 * MB), "application/octet-stream"))
    body = setup["owner"].ok(r, 201)
    assert body["errors"] is None and body["success"][0]["file"]["size"] == 19 * MB


def test_file_over_the_limit_is_refused_and_others_still_upload(setup):
    owner, task = setup["owner"], setup["task"]
    before = owner.ok(owner.get(f"/tasks/{task}/attachments"))["total"]
    r = upload(owner, task, ("small.txt", b"s", "text/plain"),
               ("too-big.bin", b"a" * (20 * MB + 1), "application/octet-stream"))
    body = owner.ok(r, 201)
    assert [s["file"]["name"] for s in body["success"]] == ["small.txt"]
    assert [e["code"] for e in body["errors"]] == [4012]
    assert owner.ok(owner.get(f"/tasks/{task}/attachments"))["total"] == before + 1


@pytest.mark.xfail(strict=True, reason="Bug F6: the message says the limit is 0 bytes")
def test_size_error_message_states_the_real_limit(setup):
    r = upload(setup["owner"], setup["task"], ("too-big.bin", b"a" * (20 * MB + 1), "application/octet-stream"))
    message = r.json()["errors"][0]["message"]
    assert "0 bytes" not in message and ("20" in message or str(20 * MB) in message), message


# ---------- unsafe names and content ----------

def test_folder_parts_are_removed_from_the_file_name(setup):
    att = new_attachment(setup, name="../../evil.txt", data=b"evil")
    assert att["file"]["name"] == "evil.txt"
    app = FILES_DIR.parent.parent
    assert not any((d / "evil.txt").exists() for d in (app, app.parent, FILES_DIR.parent))


def test_html_file_is_downloaded_not_shown_as_a_page(setup):
    att = new_attachment(setup, name="page.html", data=b"<script>alert(1)</script>")
    r = setup["owner"].get(f"/tasks/{setup['task']}/attachments/{att['id']}")
    assert r.headers["content-disposition"].startswith("attachment")
    assert r.headers.get("x-content-type-options") == "nosniff"
