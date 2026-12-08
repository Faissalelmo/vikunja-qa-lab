# Vikunja QA lab

Testing a real open-source task manager that we did not write: [Vikunja](https://github.com/go-vikunja/vikunja) v2.8.0. Independent project, not linked to its authors.

**Status: phases 1 to 5, 7 and 8 done; phase 6 (GitHub Actions) is ready but waiting for the account's Actions to start.** 382 tests: API, website journeys, accessibility, security and AI-suggested tests, the browser ones in Chromium, Firefox and WebKit. Last full run (2026-12-08): 313 passed, 32 failed as expected (each one is a finding in [findings](docs/findings.md)), 37 skipped on purpose in some engines, 0 failed. Plus 8 tests of the real login limit, run separately: all pass. [Load tests](docs/load.md): fast with 100 people, but on SQLite some saves fail from 25 people. Nothing has been reported to the Vikunja project.

- [Test plan](docs/test_plan.md) | [Findings](docs/findings.md) | [Load](docs/load.md) | [Accessibility](docs/accessibility.md) | [Security](docs/security.md) | [AI-suggested tests](docs/ai_suggested_tests.md) | [Dashboard](dashboard/index.html) (open the file in a browser)
- [App under test](docs/app_under_test.md) | [Known issues](docs/known_issues.md) | [Manual sessions](docs/sessions)

```powershell
python -m venv .venv; .venv\Scripts\activate; pip install -r requirements.txt; playwright install chromium firefox webkit
.\start_app.ps1 -Fresh    # needs .app\vikunja.exe, see docs/app_under_test.md
pytest -q                 # everything except the real login limit; browser tests run in all 3 engines
.un_tests.ps1           # the same, and saves the result in resultsuns for the dashboard
python dashboard/build.py # rebuilds dashboard/index.html from the saved results
pytest tests/test_web.py -k webkit --headed   # watch the website tests in one engine
.\run_load.ps1            # load tests, needs k6 (winget install GrafanaLabs.k6), about 12 minutes
.\stop_app.ps1
```

Real login limit (10 per minute), which the other tests cannot run with:

```powershell
.\stop_app.ps1; .\start_app.ps1 -RealLimits
pytest tests/test_login_limit.py -m login_limit   # about 90 seconds
.\stop_app.ps1; .\start_app.ps1
```

Built with an AI coding assistant.
