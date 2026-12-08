import pytest

from tests.vikunja import Api


@pytest.fixture(scope="session", autouse=True)
def app_is_up():
    try:
        Api().get("/info")
    except Exception:
        pytest.exit("Vikunja is not running: start it with start_app.ps1", returncode=3)
