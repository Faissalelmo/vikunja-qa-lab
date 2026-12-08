// Shared helpers for the k6 load tests. Fake users on our own copy (127.0.0.1) only.
import http from 'k6/http';

export const URL = __ENV.URL || 'http://127.0.0.1:3456';
export const API = URL + '/api/v2';
const PASSWORD = 'Secret-pass-1';

export function auth(token) {
  return { headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json' } };
}

export function mergeParams(token, name) {
  return { headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/merge-patch+json' }, tags: { name } };
}

function must(res, what) {
  if (res.status !== 200 && res.status !== 201) {
    throw new Error(`${what}: ${res.status} ${String(res.body).slice(0, 200)}`);
  }
  return res.json();
}

export function newUser(prefix) {
  const name = prefix + Math.random().toString(16).slice(2, 12);
  must(http.post(API + '/register', JSON.stringify({ username: name, email: name + '@example.com', password: PASSWORD }),
    { headers: { 'Content-Type': 'application/json' } }), 'register');
  const login = must(http.post(API + '/login', JSON.stringify({ username: name, password: PASSWORD }),
    { headers: { 'Content-Type': 'application/json' } }), 'login');
  return { name, token: login.token };
}

// One owner, one shared project with `tasks` tasks, and `members` users who may read and write it.
// Everything is created one request at a time, because SQLite refuses parallel writes (finding F3).
export function makeTeam(members, tasks) {
  const owner = newUser('lo');
  const project = must(http.post(API + '/projects', JSON.stringify({ title: 'Team load project' }), auth(owner.token)), 'project');
  const views = must(http.get(`${API}/projects/${project.id}/views`, auth(owner.token)), 'views').items;
  const list = views.find((v) => v.view_kind === 'list').id;
  const words = ['report', 'invoice', 'meeting', 'design', 'review', 'deploy', 'budget', 'hiring'];
  const taskIds = [];
  for (let i = 0; i < tasks; i++) {
    const t = must(http.post(`${API}/projects/${project.id}/tasks`,
      JSON.stringify({ title: `${words[i % words.length]} ${i}`, priority: i % 6 }), auth(owner.token)), 'task');
    taskIds.push(t.id);
  }
  const users = [owner];
  for (let i = 1; i < members; i++) {
    const u = newUser('lm');
    must(http.post(`${API}/projects/${project.id}/users`, JSON.stringify({ username: u.name, permission: 1 }), auth(owner.token)), 'share');
    users.push(u);
  }
  return { project: project.id, list, taskIds, users, words };
}

// Small result file for the dashboard (phase 7): only the numbers we report.
// Setup requests are left out: only the requests made during the measured `seconds` count.
export function summary(data, name, seconds, extra) {
  const m = data.metrics;
  const trend = (k) => (m[k] ? {
    p50: round(m[k].values['p(50)']), p95: round(m[k].values['p(95)']),
    p99: round(m[k].values['p(99)']), max: round(m[k].values.max), count: m[k].values.count,
  } : null);
  const result = {
    test: name, date: new Date().toISOString(), app: 'Vikunja v2.8.0, SQLite, Windows, same PC as k6',
    seconds, requests: count(m.read_ms) + count(m.write_ms),
    per_second: round((count(m.read_ms) + count(m.write_ms)) / seconds),
    error_share: m.errors ? round(m.errors.values.rate, 4) : 0,
    server_errors: m.server_errors ? m.server_errors.values.count : 0,
    read_ms: trend('read_ms'), write_ms: trend('write_ms'),
    thresholds_ok: Object.fromEntries(Object.entries(m).filter(([, v]) => v.thresholds)
      .map(([k, v]) => [k, Object.values(v.thresholds).every((t) => t.ok)])),
    ...extra,
  };
  return result;
}

function count(metric) {
  return metric ? metric.values.count : 0;
}

function round(x, digits = 1) {
  const f = 10 ** digits;
  return Math.round(x * f) / f;
}
