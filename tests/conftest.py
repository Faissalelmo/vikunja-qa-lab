import pytest

from tests.vikunja import IN_SETUP, Api


@pytest.hookimpl(wrapper=True)
def pytest_fixture_setup(fixturedef, request):
    """Mark fixture building, so tests/vikunja.py may try a request again after a known 500 (issue #4512)."""
    token = IN_SETUP.set(True)
    try:
        return (yield)
    finally:
        IN_SETUP.reset(token)


@pytest.fixture(scope="session", autouse=True)
def app_is_up():
    try:
        Api().get("/info")
    except Exception:
        pytest.exit("Vikunja is not running: start it with start_app.ps1", returncode=3)
