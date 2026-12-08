"""Small helper for the Vikunja API v2. Fake users on a local test copy only."""
import uuid

import httpx

URL = "http://127.0.0.1:3456"
PASSWORD = "Secret-pass-1"


class Api:
    def __init__(self, token=None):
        self.c = httpx.Client(base_url=URL + "/api/v2", timeout=15)
        self.token = token

    @property
    def h(self):
        return {"Authorization": "Bearer " + self.token} if self.token else {}

    def get(self, path, **kw):
        return self.c.get(path, headers=self.h, **kw)

    def post(self, path, json=None, **kw):
        return self.c.post(path, headers=self.h, json=json, **kw)

    def put(self, path, json=None, **kw):
        return self.c.put(path, headers=self.h, json=json, **kw)

    def delete(self, path, **kw):
        return self.c.delete(path, headers=self.h, **kw)

    def merge(self, path, changes):
        """Change only the given fields (JSON Merge Patch)."""
        return self.c.patch(path, headers={**self.h, "Content-Type": "application/merge-patch+json"},
                            content=httpx.Request("X", "/", json=changes).content)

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
