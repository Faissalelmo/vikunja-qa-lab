"""Small helper for the Vikunja API v2. Fake users on a local test copy only."""
import contextvars
import time
import uuid
import warnings

import httpx

URL = "http://127.0.0.1:3456"
PASSWORD = "Secret-pass-1"

# True while pytest builds a fixture (set by conftest.py). Only then, a 500 answer is tried again:
# on SQLite a single request sometimes gets "database is locked" (known Vikunja issue #4512, our K2).
# Requests made inside a test are never tried again, so a real failure still shows.
IN_SETUP = contextvars.ContextVar("in_setup", default=False)
SETUP_TRIES = 3


def _send(call, method, path):
    r = call()
    for _ in range(SETUP_TRIES - 1):
        if r.status_code != 500 or not IN_SETUP.get():
            break
        warnings.warn(f"set-up request {method} {path} got 500, tried again (known issue #4512, K2)")
        time.sleep(0.5)
        r = call()
    return r


class Api:
    def __init__(self, token=None):
        self.c = httpx.Client(base_url=URL + "/api/v2", timeout=15)
        self.token = token

    @property
    def h(self):
        return {"Authorization": "Bearer " + self.token} if self.token else {}

    def get(self, path, **kw):
        return _send(lambda: self.c.get(path, headers=self.h, **kw), "GET", path)

    def post(self, path, json=None, **kw):
        return _send(lambda: self.c.post(path, headers=self.h, json=json, **kw), "POST", path)

    def put(self, path, json=None, **kw):
        return _send(lambda: self.c.put(path, headers=self.h, json=json, **kw), "PUT", path)

    def delete(self, path, **kw):
        return _send(lambda: self.c.delete(path, headers=self.h, **kw), "DELETE", path)

    def merge(self, path, changes):
        """Change only the given fields (JSON Merge Patch)."""
        return _send(lambda: self.c.patch(path, headers={**self.h, "Content-Type": "application/merge-patch+json"},
                                          content=httpx.Request("X", "/", json=changes).content), "PATCH", path)

    def ok(self, r, *codes):
        assert r.status_code in (codes or (200, 201)), f"{r.request.method} {r.request.url.path}: {r.status_code} {r.text[:300]}"
        return r.json() if r.content else None


def new_user():
    name = "u" + uuid.uuid4().hex[:12]
    a = Api()
    a.ok(a.post("/register", {"username": name, "email": f"{name}@example.com", "password": PASSWORD}))
    a.token = a.ok(a.post("/login", {"username": name, "password": PASSWORD}))["token"]
    a.name = name
    return a


def link_share_user(owner, project_id, permission):
    share = owner.ok(owner.post(f"/projects/{project_id}/shares", {"permission": permission}))
    a = Api()
    a.token = a.ok(a.post(f"/shares/{share['hash']}/auth", {}))["token"]
    a.name = "link share"
    return a
