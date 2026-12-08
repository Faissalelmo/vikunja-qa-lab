"""Security checks from Vikunja's security policy (SECURITY.md, "What we care about") and common web rules.

Phase 2 already covers who may see or change what (test_permissions.py), login and tokens (test_auth.py)
and files (test_attachments.py). Here: forged login keys, other websites, stored web code (XSS) in the
website, and the headers a browser uses to protect a page. The real login limit is in test_login_limit.py.
"""
import base64
import http.server
import json
import threading

import httpx
import pytest

from tests.vikunja import URL, new_user

API = URL + "/api/v2"


def b64(data):
    return base64.urlsafe_b64encode(json.dumps(data, separators=(",", ":")).encode()).decode().rstrip("=")


def unb64(part):
    return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))


@pytest.fixture(scope="module")
def me():
    return new_user()


# ---------- login keys (JWT) ----------

def forged(token):
    head, claims, sig = token.split(".")
    c = unb64(claims)
    return {
        "no signature method (alg none)": b64({"alg": "none", "typ": "JWT"}) + "." + claims + ".",
        "other user id, old signature": head + "." + b64({**c, "id": 1}) + "." + sig,
        "made admin, old signature": head + "." + b64({**c, "is_admin": True}) + "." + sig,
        "later expiry, old signature": head + "." + b64({**c, "exp": c["exp"] + 86400}) + "." + sig,
        "signature removed": head + "." + claims + ".",
    }


@pytest.mark.parametrize("kind", ["no signature method (alg none)", "other user id, old signature",
                                  "made admin, old signature", "later expiry, old signature", "signature removed"])
def test_forged_login_key_is_refused(me, kind):
    token = forged(me.token)[kind]
    assert httpx.get(API + "/user", headers={"Authorization": "Bearer " + token}).status_code == 401


def test_login_key_is_short_lived(me):
    c = unb64(me.token.split(".")[1])
    assert c["exp"] - c["iat"] <= 3600, f"login key lives {c['exp'] - c['iat']} seconds"  # 600 seen on 2026-12-07


# ---------- other websites (CORS) ----------

def test_other_website_cannot_read_the_api(me):
    for r in (httpx.get(API + "/projects", headers={**me.h, "Origin": "https://evil.example"}),
              httpx.options(API + "/projects", headers={"Origin": "https://evil.example",
                                                       "Access-Control-Request-Method": "GET",
                                                       "Access-Control-Request-Headers": "authorization"})):
        assert "access-control-allow-origin" not in r.headers, r.headers


def test_own_website_may_read_the_api(me):
    r = httpx.get(API + "/projects", headers={**me.h, "Origin": URL})
    assert r.headers.get("access-control-allow-origin") == URL


# ---------- stored web code (XSS), in all three engines ----------

PAYLOAD = (
    "<p>text</p>"
    "<img src=x onerror=\"window.__xss=(window.__xss||[]).concat('img')\">"
    "<script>window.__xss=(window.__xss||[]).concat('script')</script>"
    "<svg onload=\"window.__xss=(window.__xss||[]).concat('svg')\"></svg>"
    "<a href=\"javascript:window.__xss=1\">link</a>"
    "<iframe srcdoc=\"<script>parent.__xss=(parent.__xss||[]).concat('iframe')</script>\"></iframe>"
    "<details open ontoggle=\"window.__xss=(window.__xss||[]).concat('details')\">d</details>"
)


@pytest.fixture(scope="module")
def stored():
    """Web code saved through the API, which skips the cleaning the website's editor does."""
    u = new_user()
    project = u.ok(u.post("/projects", {"title": "XSS <img src=x onerror=window.__xss=1>", "description": PAYLOAD}))
    task = u.ok(u.post(f"/projects/{project['id']}/tasks", {"title": "XSS task", "description": PAYLOAD}))
    u.ok(u.post(f"/tasks/{task['id']}/comments", {"comment": PAYLOAD}))
    label = u.ok(u.post("/labels", {"title": "<img src=x onerror=window.__xss=1>", "description": PAYLOAD}))
    u.ok(u.post(f"/tasks/{task['id']}/labels", {"label_id": label["id"]}))
    return u, project, task, label


def test_server_keeps_web_code_as_sent(stored):
    """Not a problem by itself: the website must clean it when showing it (next test). Noted for other clients."""
    u, _, task, _ = stored
    assert "onerror=" in u.ok(u.get(f"/tasks/{task['id']}"))["description"]


@pytest.mark.parametrize("where", ["task page (description, comment, label)", "project list",
                                   "project settings", "labels", "label settings", "home"])
def test_stored_web_code_does_not_run(page, stored, where):
    u, project, task, label = stored
    path = {"task page (description, comment, label)": f"/tasks/{task['id']}",
            "project list": f"/projects/{project['id']}", "project settings": f"/projects/{project['id']}/settings/edit",
            "labels": "/labels", "label settings": f"/labels/{label['id']}/edit", "home": "/"}[where]
    dialogs = []
    page.on("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))
    page.goto(URL + "/login")
    page.evaluate("t => localStorage.setItem('token', t)", u.token)
    page.goto(URL + path)
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(800)
    assert page.evaluate("window.__xss || null") is None
    assert page.locator("a[href^='javascript']").count() == 0
    assert dialogs == []


# ---------- protective headers (finding S1) ----------

@pytest.mark.xfail(strict=True, reason="Question S1: the website sends no Content-Security-Policy, X-Frame-Options, "
                                       "X-Content-Type-Options or Referrer-Policy")
@pytest.mark.parametrize("header", ["content-security-policy", "x-frame-options", "x-content-type-options",
                                    "referrer-policy"])
def test_website_sends_protective_header(header):
    assert header in httpx.get(URL + "/").headers


@pytest.fixture
def other_website():
    """A tiny website on another address (localhost, not 127.0.0.1) that puts Vikunja in a frame.
    A blank page is not enough: browsers refuse to load a website in a frame of about:blank anyway."""
    class Page(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(f'<iframe id="f" src="{URL}/login" width="800" height="600"></iframe>'.encode())

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Page)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://localhost:{server.server_port}/"
    server.shutdown()


@pytest.mark.only_browser("chromium")
@pytest.mark.xfail(strict=True, reason="Question S1: any other website can show Vikunja inside a frame (clickjacking)")
def test_other_website_cannot_show_vikunja_in_a_frame(page, other_website):
    page.goto(other_website)
    page.wait_for_timeout(3000)  # time for a blocked frame to stay empty, or a normal one to load
    assert page.frame_locator("#f").locator("#username").count() == 0, "the login page loaded inside another site's frame"
