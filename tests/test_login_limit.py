"""The real login limit: 10 requests per minute per address to the routes that need no login.

Only with the default limit, which the other tests cannot use:
    .\\stop_app.ps1; .\\start_app.ps1 -RealLimits
    pytest tests/test_login_limit.py -m login_limit
    .\\stop_app.ps1; .\\start_app.ps1
Expected results: config description of `ratelimit.noauthlimit` (default 10 per 60 seconds, "can't be disabled"
says the security policy) and the API description.
"""
import time
import uuid

import httpx
import pytest

from tests.vikunja import PASSWORD, URL

pytestmark = pytest.mark.login_limit


@pytest.fixture(scope="module")
def c():
    with httpx.Client(base_url=URL + "/api/v2", timeout=10) as client:
        yield client


@pytest.fixture(scope="module")
def fresh_minute(c):
    """Wait for a new counting window, so that all 10 requests are ours."""
    probe = c.post("/login", json={"username": "nobody", "password": "x"})
    if "x-ratelimit-limit" not in probe.headers:
        pytest.skip("no login limit answer: start the app with start_app.ps1 -RealLimits")
    if int(probe.headers["x-ratelimit-limit"]) > 10:
        pytest.skip("the app runs with the raised test limit: start it with start_app.ps1 -RealLimits")
    time.sleep(max(0, int(probe.headers["x-ratelimit-reset"]) - time.time()) + 1)


@pytest.fixture(scope="module")
def blocked(c, fresh_minute):
    """Register (1 request), then wrong passwords until the limit answers. Returns the user and all answers."""
    name = "rl" + uuid.uuid4().hex[:10]
    answers = [c.post("/register", json={"username": name, "email": f"{name}@example.com", "password": PASSWORD})]
    while answers[-1].status_code != 429 and len(answers) < 20:
        answers.append(c.post("/login", json={"username": name, "password": "Wrong-pass-1"}))
    return name, answers


def test_eleventh_request_in_a_minute_is_refused(blocked):
    _, answers = blocked
    assert [r.status_code for r in answers] == [201] + [403] * 9 + [429]
    assert [int(r.headers["x-ratelimit-remaining"]) for r in answers[:10]] == list(range(9, -1, -1))


def test_refusal_says_when_to_try_again(blocked):
    last = blocked[1][-1]
    assert 0 < int(last.headers["retry-after"]) <= 60


@pytest.mark.parametrize("fake_address", [{"X-Forwarded-For": "1.2.3.4"}, {"X-Real-IP": "5.6.7.8"},
                                          {"Forwarded": "for=9.9.9.9"}])
def test_faked_address_header_does_not_escape_the_limit(c, blocked, fake_address):
    name, _ = blocked
    assert c.post("/login", json={"username": name, "password": PASSWORD}, headers=fake_address).status_code == 429


def test_right_password_also_waits_and_api_v1_shares_the_count(c, blocked):
    name, _ = blocked
    assert c.post("/login", json={"username": name, "password": PASSWORD}).status_code == 429
    assert httpx.post(URL + "/api/v1/login", json={"username": name, "password": PASSWORD}).status_code == 429


def test_public_app_info_is_not_counted(c, blocked):
    assert c.get("/info").status_code == 200


def test_login_works_again_after_the_wait(c, blocked):
    name, answers = blocked
    time.sleep(int(answers[-1].headers["retry-after"]) + 1)
    assert c.post("/login", json={"username": name, "password": PASSWORD}).status_code == 200
