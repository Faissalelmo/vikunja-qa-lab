// Only writes, at a fixed speed: RATE new tasks per second for SECONDS seconds, from 20 team members.
// Measures when SQLite starts refusing writes ("database is locked", finding F3).
// Run: k6 run -e RATE=10 -e SECONDS=30 load/writes.js   (or run_load.ps1 for every speed)
import http from 'k6/http';
import { check } from 'k6';
import { Counter, Rate, Trend } from 'k6/metrics';
import { API, auth, makeTeam, summary } from './lib.js';

const RATE = Number(__ENV.RATE || 10);
const SECONDS = Number(__ENV.SECONDS || 30);

const writeMs = new Trend('write_ms', true);
const errors = new Rate('errors');
const serverErrors = new Counter('server_errors');

export const options = {
  setupTimeout: '300s',
  scenarios: {
    writes: {
      executor: 'constant-arrival-rate', rate: RATE, timeUnit: '1s', duration: `${SECONDS}s`,
      preAllocatedVUs: Math.max(10, RATE * 2), maxVUs: Math.max(50, RATE * 10),
    },
  },
  summaryTrendStats: ['p(50)', 'p(95)', 'p(99)', 'max', 'count'],
  thresholds: { write_ms: ['p(95)<1000'], errors: ['rate<0.01'] },
};

export function setup() {
  return makeTeam(20, 0);
}

export default function (team) {
  const me = team.users[Math.floor(Math.random() * team.users.length)];
  const res = http.post(`${API}/projects/${team.project}/tasks`, JSON.stringify({ title: 'load write' }),
    { ...auth(me.token), tags: { name: 'create task' } });
  writeMs.add(res.timings.duration);
  const ok = res.status === 201;
  errors.add(!ok);
  // The answer only says "unexpected error occurred"; run_load.ps1 reads the cause from the app log.
  if (res.status >= 500) serverErrors.add(1);
  else if (!ok) console.warn(`unexpected ${res.status}: ${String(res.body).slice(0, 200)}`);
  check(res, { 'created (201)': () => ok });
}

// After the run: count the tasks really saved, to see whether a refused write was half-saved.
export function teardown(team) {
  const owner = team.users[0];
  let saved = 0;
  for (let page = 1; ; page++) {
    const r = http.get(`${API}/projects/${team.project}/views/${team.list}/tasks?per_page=50&page=${page}&filter=done%3Dfalse%7C%7Cdone%3Dtrue`,
      auth(owner.token));
    const items = r.json().items || [];
    saved += items.length;
    if (items.length < 50) break;
  }
  console.log(`saved_tasks=${saved}`);
}

export function handleSummary(data) {
  const created = data.metrics.checks ? data.metrics.checks.values.passes : 0;
  const result = summary(data, 'writes', SECONDS, { target_per_second: RATE, created });
  const file = `${__ENV.OUT || 'results/load'}/writes-${String(RATE).padStart(3, '0')}.json`;
  return {
    [file]: JSON.stringify(result, null, 2),
    stdout: `writes target=${RATE}/s done=${result.per_second}/s write p95=${result.write_ms.p95}ms ` +
      `errors=${(result.error_share * 100).toFixed(2)}% 500s=${result.server_errors} created=${created}\n`,
  };
}
