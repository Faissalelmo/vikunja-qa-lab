# Security checks (phase 5)

**Question:** does Vikunja v2.8.0 protect users the way its security policy says?
**Expected results:** Vikunja's [SECURITY.md](https://github.com/go-vikunja/vikunja/blob/main/SECURITY.md) (trust model and "What we care about"), the config description, and common web rules.
**Tests:** `tests/test_security.py`, `tests/test_login_limit.py`; earlier `test_permissions.py`, `test_auth.py`, `test_attachments.py` (phase 2). Date: 2026-12-07.
**Safety:** only our own copy on 127.0.0.1, fake users. No attack tools, no other systems. Anything that looks like a vulnerability goes privately to the authors, after the project owner's OK.

## Results

| Check | Result |
|---|---|
| Forged login keys (JWT): "alg none", other user id, made admin, later expiry, signature removed | All 5 refused (401) |
| Life of a login key | 10 minutes, then renewed |
| Another website reading the API (CORS) | Refused: only the app's own address is allowed |
| Stored web code (XSS) in task description, comment, label, project title and description; 6 pages; Chromium, Firefox, WebKit | Nothing ran: no script, no `javascript:` link, no frame, no pop-up |
| Real login limit (default 10 per minute per address) | Works as described, details below |
| Protective headers on the website | **Missing (S1)**, details below |
| Who may see or change what, tokens, passwords, files | Phase 2: matches the policy (see findings.md) |

**Stored web code:** the server keeps what it gets, unchanged (`onerror=` is still in the saved description); the website removes the dangerous parts when it shows it. That is safe in the website. Other places that show this text must clean it too: emails (in the policy's scope, but email is not set up on our copy, so not tested), the mobile and desktop apps (not tested).

## Real login limit

Our test copy raises the limit to 10000 per minute, because the other tests register many users. For this check the app runs with its default (`start_app.ps1 -RealLimits`), and `pytest tests/test_login_limit.py -m login_limit` (about 90 seconds):

- Requests 1 to 10 in a minute (1 registration, 9 wrong passwords) get normal answers, with `X-RateLimit-Remaining` going 9, 8 ... 0.
- The 11th gets **429 Too Many Requests** with `Retry-After` (59 seconds).
- **A faked address does not escape it:** `X-Forwarded-For`, `X-Real-IP` and `Forwarded` headers are ignored, so one computer cannot pretend to be many.
- The right password also waits, and API v1 shares the same count.
- After the wait, login works again.

Note, not a problem: the limit counts per address, so people behind one office address share the 10 tries. The security policy says this limit is on purpose and "can't be disabled".

## S1: no protective headers on the website (question)

`GET /` sends none of: `Content-Security-Policy`, `X-Frame-Options` (or CSP `frame-ancestors`), `X-Content-Type-Options`, `Referrer-Policy`.
Shown in a test: a page on another address (`localhost` instead of `127.0.0.1`) can show Vikunja's login page inside a frame. That is what clickjacking needs: a hidden Vikunja page under a fake button.

Why a question and not a vulnerability:
- The security policy says the admin controls "whatever the server sends to browsers", and many admins put Vikunja behind a web server (nginx, Caddy) that can add these headers.
- The policy does not list missing headers either way.
- Vikunja's own preview website sets `X-Frame-Options = "DENY"` (`frontend/netlify.toml`), and its desktop app sets a Content-Security-Policy, so the project already uses them where it hosts the website itself.

Advice for a team: add these headers in the web server in front of Vikunja. Possible report: a hardening suggestion (public issue), after the project owner's OK.

## Not tested

Emails, OIDC and TOTP login, CalDAV, webhooks and other outgoing requests (SSRF), imports, the mobile and desktop apps, denial of service. No automatic scanner (such as OWASP ZAP) was run: the PC was short of memory, and the policy asks for a reproducible script for each report, which scanners do not give.
