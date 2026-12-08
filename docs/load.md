# Load tests (phase 4)

**Question:** is Vikunja v2.8.0 on SQLite fast and reliable enough for a small team?
**Tool:** k6 v2.4.0. Scripts in `load/`, runner `run_load.ps1`, one result file per run in `results/load/`.

## How we test

**Team test (`load/team.js`):** 1, 10, 25, 50 and 100 people work at the same time in one shared project with 200 tasks, 60 seconds per team size.
Each person, in a loop: list projects, open the task list, search, open a task, and in 2 loops out of 5 create or change a task.
Between steps each person "thinks" for 1 to 3 seconds, like a real user, so 100 people make far fewer requests than 100 scripts without pauses.

**Write test (`load/writes.js`):** only "create task", at a fixed speed: 5, 10, 20, 40 and 80 per second, 30 seconds each.
After each run we count the tasks really saved, and the "database is locked" lines in the app log.

**Our targets** (Vikunja publishes none; these are common targets for a web app used by people):
- 95% of reads answer in under 500 ms, 95% of writes in under 1000 ms
- fewer than 1% of requests fail

**Not a test of the hardware:** k6 and Vikunja run on the same laptop (16 CPU threads, Windows 11), so k6 takes some of the computer's power. Results show the shape (when errors start), not exact numbers for a server.

## Results

Two full runs on 2026-12-07 (`results/load/20261207-1544` and `results/load/20261207-1555`). Numbers are "run 1 / run 2".

### Team test: speed is fine, some saves fail from 25 people

| People | Requests per second | Reads, 95% under (ms) | Slowest read (ms) | Writes, 95% under (ms) | Failed writes |
|---|---|---|---|---|---|
| 1 | 0.6 / 0.5 | 15 / 16 | 19 / 19 | 13 / 17 | 0 of 5 / 0 of 4 |
| 10 | 5.4 / 5.4 | 16 / 17 | 61 / 59 | 21 / 22 | 0 of 28 / 0 of 29 |
| 25 | 13.4 / 13.3 | 15 / 19 | 113 / 144 | 20 / 22 | **1 of 76** / 0 of 73 |
| 50 | 26.8 / 26.4 | 16 / 23 | 212 / 245 | 20 / 29 | **3 of 133 / 3 of 132** (2.3%) |
| 100 | 53.5 / 52.9 | 24 / 29 | 475 / 741 | 25 / 28 | **11 of 300 / 17 of 280** (3.7% / 6.1%) |

- **Speed:** far inside our targets at every size. Even with 100 people, 95% of answers come in under 30 ms; the slowest single read was 0.74 s.
- **Errors:** every failed request was a save (create or change a task), every one was a 500 with "unexpected error occurred", and for every one the app log says `database is locked` (finding F3). No read ever failed.
- **Our "fewer than 1% of requests fail" target passed every time, and still hides the problem:** reads are 9 requests out of 10, so they dilute the failures. Counted on saves only, a person in a team of 50 sees about 1 failed save in 40. The table shows saves separately for that reason.
- One more answer, not an error: changing a task to the value it already has gets 304 with an empty body (finding F7). The team test counts it as a success.

### Write test: when SQLite starts refusing

| New tasks per second | Failed | Created (answer 201) | Really saved |
|---|---|---|---|
| 5 | 0 / 0 | 150 / 151 | 150 / 151 |
| 10 | 0 / 1 (0.3%) | 301 / 299 | 301 / 299 |
| 20 | 25 / 25 (4.2%) | 576 / 575 | 576 / 575 |
| 40 | 175 / 168 (14%) | 1026 / 1032 | 1026 / 1032 |
| 80 | 1051 / 1085 (44%) | 1350 / 1315 | 1350 / 1315 |

- Up to 10 saves per second almost always work; from 20 per second, 1 save in 25 fails; at 80 per second almost half fail.
- **No data problem:** every "created" answer is a saved task, and no refused save was half-saved. Failed saves answer fast (about 6 ms in the log): the app does not wait and try again, it refuses at once.
- Saves that work stay fast (95% under 42 ms even at 80 per second).

## What this means for a team

- **Up to about 10 people on SQLite:** no failures seen in either run.
- **25 people and more:** expect occasional "unexpected error" messages when saving. The person must save again; nothing is lost or doubled.
- **For a bigger team, use PostgreSQL or MySQL**, as Vikunja's own `/info` (`concurrent_writes: false`) suggests. Not tested here (see test plan).

## Limits of these results

- One laptop runs both k6 and the app; a server would differ.
- Each size ran 60 seconds (writes 30 seconds), twice. Small error counts (1 of 76) are not a precise rate; the trend is what both runs agree on.
- One shared project with 200 tasks. Bigger projects, files, and the website itself were not part of the load.
