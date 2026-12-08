// A team working in one shared project. Each virtual user is one person:
// list projects, open the task list, search, open a task, and sometimes create or change a task,
// with 1 to 3 seconds of "thinking" between steps.
// Run: k6 run -e USERS=10 -e SECONDS=60 load/team.js   (or run_load.ps1 for every team size)
import http from 'k6/http';
import { check, sleep } from 'k6';
import exec from 'k6/execution';
import { Counter, Rate, Trend } from 'k6/metrics';
import { API, auth, makeTeam, mergeParams, summary } from './lib.js';

const USERS = Number(__ENV.USERS || 10);
const SECONDS = Number(__ENV.SECONDS || 60);

const readMs = new Trend('read_ms', true);
const writeMs = new Trend('write_ms', true);
const errors = new Rate('errors');
const serverErrors = new Counter('server_errors');

export const options = {
  setupTimeout: '300s',
  scenarios: { team: { executor: 'constant-vus', vus: USERS, duration: `${SECONDS}s` } },
  summaryTrendStats: ['p(50)', 'p(95)', 'p(99)', 'max', 'count'],
  // Our own targets for a small team (Vikunja publishes none): see docs/load.md.
  thresholds: {
    read_ms: ['p(95)<500'],
    write_ms: ['p(95)<1000'],
    errors: ['rate<0.01'],
  },
};

export function setup() {
  return makeTeam(USERS, 200);
}

function record(res, trend, okStatus, alsoOk) {
  trend.add(res.timings.duration);
  const ok = res.status === okStatus || res.status === alsoOk;
  errors.add(!ok);
  // The answer only says "unexpected error occurred"; run_load.ps1 reads the cause from the app log.
  if (res.status >= 500) serverErrors.add(1);
  else if (!ok) console.warn(`unexpected ${res.status} on ${res.request.method} ${res.request.url}: ${String(res.body).slice(0, 200)}`);
  check(res, { [`${res.request.method} ${okStatus}`]: () => ok });
  return ok;
}

export default function (team) {
  const me = team.users[(exec.vu.idInTest - 1) % team.users.length];
  const a = auth(me.token);
  const tag = (name) => ({ ...a, tags: { name } });

  record(http.get(`${API}/projects`, tag('projects')), readMs, 200);
  sleep(1 + Math.random() * 2);

  record(http.get(`${API}/projects/${team.project}/views/${team.list}/tasks?per_page=50`, tag('task list')), readMs, 200);
  sleep(1 + Math.random() * 2);

  const word = team.words[Math.floor(Math.random() * team.words.length)];
  record(http.get(`${API}/tasks?s=${word}`, tag('search')), readMs, 200);
  sleep(1 + Math.random() * 2);

  const id = team.taskIds[Math.floor(Math.random() * team.taskIds.length)];
  record(http.get(`${API}/tasks/${id}`, tag('open task')), readMs, 200);

  const roll = Math.random();
  if (roll < 0.2) {
    sleep(1 + Math.random() * 2);
    record(http.post(`${API}/projects/${team.project}/tasks`,
      JSON.stringify({ title: `new ${word} by ${me.name}` }), tag('create task')), writeMs, 201);
  } else if (roll < 0.4) {
    sleep(1 + Math.random() * 2);
    // 304 = the task already had this priority (finding F7): nothing to save, not an error.
    record(http.patch(`${API}/tasks/${id}`, JSON.stringify({ priority: Math.floor(Math.random() * 6) }),
      mergeParams(me.token, 'change task')), writeMs, 200, 304);
  }
  sleep(1 + Math.random() * 2);
}

export function handleSummary(data) {
  const result = summary(data, 'team', SECONDS, { users: USERS });
  const file = `${__ENV.OUT || 'results/load'}/team-${String(USERS).padStart(3, '0')}.json`;
  return { [file]: JSON.stringify(result, null, 2), stdout: oneLine(result) + '\n' };
}

function oneLine(r) {
  return `team users=${r.users} req/s=${r.per_second} read p95=${r.read_ms && r.read_ms.p95}ms ` +
    `write p95=${r.write_ms && r.write_ms.p95}ms errors=${(r.error_share * 100).toFixed(2)}% 500s=${r.server_errors}`;
}
