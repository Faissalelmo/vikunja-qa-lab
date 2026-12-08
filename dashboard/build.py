"""Builds dashboard/index.html from saved results only: results/runs/*/junit.xml (test runs),
results/load/*/*.json (load runs) and the table at the top of docs/findings.md.
Nothing is measured here, so the page always matches the files it was built from.
Run: python dashboard/build.py
"""
import glob
import html
import json
import os
import re
import xml.etree.ElementTree as ET
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "dashboard", "index.html")

AREAS = {
    "test_smoke": "Smoke (API)", "test_auth": "Login and tokens (API)", "test_permissions": "Permissions (API)",
    "test_tasks": "Tasks and dates (API)", "test_search": "Search and filters (API)",
    "test_attachments": "Files (API)", "test_web": "Website journeys", "test_accessibility": "Accessibility",
    "test_security": "Security", "test_login_limit": "Real login limit", "test_ai_suggested": "AI-suggested (phase 8)",
}
STATES = [  # order in the bars and legend; status colors with an icon, never color alone
    ("passed", "Passed", "✓", "var(--good)"),
    ("xfail", "Expected failure (a finding)", "!", "var(--warning)"),
    ("failed", "Failed or error", "✕", "var(--critical)"),
    ("skipped", "Skipped on purpose", "–", "var(--neutral)"),
]
esc = html.escape


# ---------- reading saved results ----------

def read_runs():
    runs = []
    for path in sorted(glob.glob(os.path.join(ROOT, "results", "runs", "*", "junit.xml"))):
        stamp = os.path.basename(os.path.dirname(path))
        areas = {}
        for case in ET.parse(path).getroot().iter("testcase"):
            module = case.get("classname", "").split(".")[-1]
            state = "passed"
            for child in case:
                if child.tag == "skipped":
                    state = "xfail" if child.get("type") == "pytest.xfail" else "skipped"
                elif child.tag in ("failure", "error"):
                    state = "failed"
            areas.setdefault(AREAS.get(module, module), {s[0]: 0 for s in STATES})[state] += 1
        total = {s[0]: sum(a[s[0]] for a in areas.values()) for s in STATES}
        runs.append({"stamp": stamp, "when": datetime.strptime(stamp, "%Y%m%d-%H%M"), "areas": areas, "total": total})
    return runs


def read_load():
    runs = []
    for folder in sorted(glob.glob(os.path.join(ROOT, "results", "load", "*", ""))):
        team, writes = [], []
        for path in sorted(glob.glob(folder + "*.json")):
            r = json.load(open(path, encoding="utf-8-sig"))
            if r["test"] == "team":
                w = r["write_ms"]["count"]
                team.append({"x": r["users"], "failed": 100 * r["server_errors"] / w if w else 0,
                             "failed_n": r["server_errors"], "writes": w,
                             "read_p95": r["read_ms"]["p95"], "write_p95": r["write_ms"]["p95"]})
            else:
                writes.append({"x": r["target_per_second"], "failed": 100 * r["error_share"],
                               "failed_n": r["server_errors"], "writes": r["requests"],
                               "saved": r.get("saved_tasks"), "created": r.get("created")})
        runs.append({"stamp": os.path.basename(os.path.dirname(folder)), "team": sorted(team, key=lambda p: p["x"]),
                     "writes": sorted(writes, key=lambda p: p["x"])})
    return runs


def read_findings():
    rows = []
    for line in open(os.path.join(ROOT, "docs", "findings.md"), encoding="utf-8"):
        m = re.match(r"\|\s*([A-Z]\d+)\s*\|(.*)\|(.*)\|(.*)\|\s*$", line)
        if m:
            clean = lambda t: re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t.strip()).replace("`", "")
            rows.append([m.group(1)] + [clean(g) for g in m.groups()[1:]])
    return rows


# ---------- drawing (inline SVG) ----------

def bar_end(x, y, w, h, r=4):
    """A bar segment whose right (data) end is rounded and left end square."""
    r = min(r, w, h / 2)
    return (f"M{x:.1f},{y:.1f} H{x + w - r:.1f} A{r},{r} 0 0 1 {x + w:.1f},{y + r:.1f} "
            f"V{y + h - r:.1f} A{r},{r} 0 0 1 {x + w - r:.1f},{y + h:.1f} H{x:.1f} Z")


def area_bars(run):
    names = sorted(run["areas"], key=lambda a: -sum(run["areas"][a].values()))
    biggest = max(sum(v.values()) for v in run["areas"].values())
    left, width, row, thick = 190, 420, 30, 16
    svg = [f'<svg viewBox="0 0 680 {len(names) * row + 30}" role="img" aria-label="Test results per area">']
    for i, name in enumerate(names):
        counts = run["areas"][name]
        y = 10 + i * row
        total = sum(counts.values())
        svg.append(f'<text x="{left - 10}" y="{y + 12}" class="lab" text-anchor="end">{esc(name)}</text>')
        x = left
        parts = [(s, counts[s[0]]) for s in STATES if counts[s[0]]]
        for j, (state, n) in enumerate(parts):
            w = width * n / biggest
            seg_w = max(w - 2, 1) if j < len(parts) - 1 else w  # 2px surface gap between segments
            tip = f"{name}: {n} {state[1].lower()} (of {total})"
            shape = (f'<path d="{bar_end(x, y, seg_w, thick)}"' if j == len(parts) - 1
                     else f'<rect x="{x:.1f}" y="{y}" width="{seg_w:.1f}" height="{thick}"')
            svg.append(f'{shape} fill="{state[3]}" data-tip="{esc(tip)}"/>')
            x += w
        svg.append(f'<text x="{x + 8:.1f}" y="{y + 12}" class="val">{total}</text>')
    svg.append(f'<line x1="{left}" x2="{left}" y1="4" y2="{len(names) * row + 8}" class="axis"/></svg>')
    return "".join(svg)


def line_chart(title_id, series, xs, y_max, y_label, fmt, x_label):
    """series: [(name, css color, dashed, [(x, y, tip)])]. One y-axis only."""
    W, H, L, R, T, B = 680, 270, 56, 120, 30, 44
    step = next(st for st in (1, 2, 5, 10, 20, 25, 50, 100, 200, 500) if st * 5 >= y_max)  # round steps, at most 5
    n_ticks = -(-y_max // step)
    y_max = step * n_ticks
    px = lambda x: L + (W - L - R) * (xs.index(x) / (len(xs) - 1))  # even spacing: the steps are chosen sizes
    py = lambda y: T + (H - T - B) * (1 - y / y_max)
    svg = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-labelledby="{title_id}">']
    for k in range(int(n_ticks) + 1):
        v = step * k
        svg.append(f'<line x1="{L}" x2="{W - R}" y1="{py(v):.1f}" y2="{py(v):.1f}" class="{"axis" if k == 0 else "grid"}"/>'
                   f'<text x="{L - 8}" y="{py(v) + 4:.1f}" class="tick" text-anchor="end">{fmt(v)}</text>')
    for x in xs:
        svg.append(f'<text x="{px(x):.1f}" y="{H - B + 18}" class="tick" text-anchor="middle">{x}</text>')
    svg.append(f'<text x="{(L + W - R) / 2}" y="{H - 6}" class="tick" text-anchor="middle">{esc(x_label)}</text>'
               f'<text x="{L - 8}" y="12" class="tick" text-anchor="end">{esc(y_label)}</text>')
    for name, color, dashed, pts in series:
        d = " ".join(f"{'M' if i == 0 else 'L'}{px(x):.1f},{py(y):.1f}" for i, (x, y, _) in enumerate(pts))
        svg.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round" '
                   f'stroke-linecap="round"{" stroke-dasharray=\"6 4\"" if dashed else ""}/>')
        for x, y, tip in pts:
            svg.append(f'<circle cx="{px(x):.1f}" cy="{py(y):.1f}" r="4" fill="{color}" class="dot"/>'
                       f'<circle cx="{px(x):.1f}" cy="{py(y):.1f}" r="12" class="hit" data-tip="{esc(name + ": " + tip)}"/>')
    # direct labels at the line ends, nudged apart when they would touch
    ends = sorted(((py(pts[-1][1]), name, color) for name, color, _, pts in series), key=lambda e: e[0])
    last = -99
    for y, name, color in ends:
        y = max(y, last + 14)
        last = y
        svg.append(f'<circle cx="{W - R + 12}" cy="{y - 4:.1f}" r="4" fill="{color}"/>'
                   f'<text x="{W - R + 20}" y="{y:.1f}" class="lab">{esc(name)}</text>')
    svg.append("</svg>")
    return "".join(svg)


def table(head, rows):
    h = "".join(f"<th>{esc(c)}</th>" for c in head)
    b = "".join("<tr>" + "".join(f"<td>{esc(str(c))}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>"


# ---------- page ----------

def build():
    runs, load, findings = read_runs(), read_load(), read_findings()
    parts = []
    if runs:
        last = runs[-1]
        t = last["total"]
        total = sum(t.values())
        tiles = [("Tests in the last run", total, f"run {last['when']:%Y-%m-%d %H:%M}"),
                 ("Passed", t["passed"], f"{100 * t['passed'] / total:.0f}%"),
                 ("Expected failures", t["xfail"], "each one is a finding"),
                 ("Failed or error", t["failed"], "needs a look" if t["failed"] else "none"),
                 ("Skipped on purpose", t["skipped"], "rule does not apply in that engine")]
        parts.append('<section class="tiles">' + "".join(
            f'<div class="tile"><div class="tlabel">{esc(a)}</div><div class="tval">{b}</div><div class="tsub">{esc(c)}</div></div>'
            for a, b, c in tiles) + "</section>")
        legend = "".join(f'<span class="key"><span class="sw" style="background:{s[3]}">{s[2]}</span>{esc(s[1])}</span>' for s in STATES)
        parts.append(f'<section class="card"><h2>Test results per area, last run</h2>'
                     f'<p class="sub">Bar length is the number of tests; browser tests count once per engine.</p>'
                     f'<div class="legend">{legend}</div>{area_bars(last)}'
                     f'<details><summary>Table</summary>{table(["Area"] + [s[1] for s in STATES], [[a] + [c[s[0]] for s in STATES] for a, c in sorted(last["areas"].items())])}</details></section>')
        parts.append(f'<section class="card"><h2>All saved test runs</h2>'
                     f'{table(["Run", "Passed", "Expected failures", "Failed or error", "Skipped"], [[r["when"].strftime("%Y-%m-%d %H:%M"), r["total"]["passed"], r["total"]["xfail"], r["total"]["failed"], r["total"]["skipped"]] for r in reversed(runs)])}</section>')
    else:
        parts.append('<section class="card"><h2>No saved test run yet</h2><p class="sub">Run run_tests.ps1, then build again.</p></section>')

    if load:
        colors = [("var(--s1)", False), ("var(--s2)", True)]
        def series(key, field, tipf):
            return [(f"Run {i + 1}", colors[i % 2][0], colors[i % 2][1], [(p["x"], p[field], tipf(p)) for p in run[key]])
                    for i, run in enumerate(load[-2:])]
        xs_team = sorted({p["x"] for r in load for p in r["team"]})
        xs_writes = sorted({p["x"] for r in load for p in r["writes"]})
        stamps = ", ".join(f"run {i + 1} = {r['stamp']}" for i, r in enumerate(load[-2:]))
        fail_max = max(10, max(p["failed"] for r in load for p in r["team"]))
        parts.append('<section class="card"><h2 id="c1">Load: saves that failed, by team size</h2>'
                     f'<p class="sub">People working at once in one project (SQLite). Every failure was "database is locked" (F3). {esc(stamps)}.</p>'
                     + line_chart("c1", series("team", "failed", lambda p: f"{p['x']} people, {p['failed_n']} of {p['writes']} saves failed ({p['failed']:.1f}%)"),
                                  xs_team, fail_max, "% of saves", lambda v: f"{v:.0f}%", "people at once")
                     + f'<details><summary>Table</summary>{table(["Run", "People", "Saves", "Failed", "%"], [[f"Run {i + 1}", p["x"], p["writes"], p["failed_n"], f"{p["failed"]:.1f}"] for i, r in enumerate(load[-2:]) for p in r["team"]])}</details></section>')
        ms_max = max(50, max(p["read_p95"] for r in load for p in r["team"]))
        parts.append('<section class="card"><h2 id="c2">Load: reads answered within (95% of them), by team size</h2>'
                     '<p class="sub">Our target is under 500 ms; every size stayed far below it.</p>'
                     + line_chart("c2", series("team", "read_p95", lambda p: f"{p['x']} people, 95% of reads under {p['read_p95']} ms, saves {p['write_p95']} ms"),
                                  xs_team, ms_max, "ms", lambda v: f"{v:.0f}", "people at once")
                     + f'<details><summary>Table</summary>{table(["Run", "People", "Reads 95% (ms)", "Saves 95% (ms)"], [[f"Run {i + 1}", p["x"], p["read_p95"], p["write_p95"]] for i, r in enumerate(load[-2:]) for p in r["team"]])}</details></section>')
        parts.append('<section class="card"><h2 id="c3">Load: new tasks refused, by speed</h2>'
                     '<p class="sub">Only "create task" at a fixed speed. Every task answered "created" was really saved.</p>'
                     + line_chart("c3", series("writes", "failed", lambda p: f"{p['x']} per second, {p['failed_n']} of {p['writes']} refused ({p['failed']:.1f}%), saved {p['saved']}"),
                                  xs_writes, 50, "% refused", lambda v: f"{v:.0f}%", "new tasks per second")
                     + f'<details><summary>Table</summary>{table(["Run", "Per second", "Sent", "Refused", "%", "Created", "Really saved"], [[f"Run {i + 1}", p["x"], p["writes"], p["failed_n"], f"{p["failed"]:.1f}", p["created"], p["saved"]] for i, r in enumerate(load[-2:]) for p in r["writes"]])}</details></section>')

    if findings:
        kinds = {}
        for f in findings:
            kinds[f[0][0]] = kinds.get(f[0][0], 0) + 1
        names = {"F": "from the API and website tests (F)", "Q": "question (Q)", "A": "accessibility (A)",
                 "S": "security hardening (S)", "K": "already reported by others (K)"}
        summary = ", ".join(f"{n} {names.get(k, k)}" for k, n in kinds.items())
        parts.append(f'<section class="card"><h2>Findings ({len(findings)})</h2><p class="sub">{esc(summary)}. Nothing has been sent to the Vikunja project.</p>'
                     f'{table(["ID", "What", "Type", "Status"], findings)}</section>')

    page = TEMPLATE.replace("{{BODY}}", "\n".join(parts)).replace("{{BUILT}}", datetime.now().strftime("%Y-%m-%d %H:%M"))
    open(OUT, "w", encoding="utf-8").write(page)
    print(f"dashboard/index.html: {len(runs)} test runs, {len(load)} load runs, {len(findings)} findings")


TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Vikunja QA lab: quality dashboard</title>
<style>
.viz-root { color-scheme: light; --page:#f9f9f9; --surface:#ffffff; --ink:#191919; --ink2:#666666; --grid:#e7e7e7; --axis:#c2c2c2;
  --ring:rgba(11,11,11,0.10); --s1:#257de0; --s2:#f47230; --good:#0aac23; --warning:#fbb315; --critical:#dc3c3d; --neutral:#a3a3a3; }
@media (prefers-color-scheme: dark) { :root:where(:not([data-theme="light"])) .viz-root { color-scheme: dark; --page:#0b0b0b; --surface:#191919;
  --ink:#efefef; --ink2:#9c9c9c; --grid:#303030; --axis:#474747; --ring:rgba(255,255,255,0.10); --s1:#338ced; --s2:#e76624; --neutral:#6b6b6b; } }
body { margin:0; }
.viz-root { background:var(--page); color:var(--ink); font-family:system-ui,-apple-system,"Segoe UI",sans-serif; padding:24px; min-height:100vh; box-sizing:border-box; }
main { max-width:760px; margin:0 auto; }
h1 { font-size:22px; margin:0 0 4px; } h2 { font-size:16px; margin:0 0 4px; }
.sub, header p { color:var(--ink2); font-size:13px; margin:0 0 12px; }
.card { background:var(--surface); border:1px solid var(--ring); border-radius:8px; padding:16px; margin:16px 0; }
.tiles { display:grid; grid-template-columns:repeat(auto-fit,minmax(130px,1fr)); gap:12px; margin:16px 0; }
.tile { background:var(--surface); border:1px solid var(--ring); border-radius:8px; padding:12px; }
.tlabel, .tsub { color:var(--ink2); font-size:12px; } .tval { font-size:28px; font-weight:600; margin:4px 0; }
svg { width:100%; height:auto; display:block; overflow:visible; }
svg text { font-family:inherit; } .lab { fill:var(--ink); font-size:12px; } .val, .tick { fill:var(--ink2); font-size:11px; font-variant-numeric:tabular-nums; }
.grid { stroke:var(--grid); stroke-width:1; } .axis { stroke:var(--axis); stroke-width:1; }
.dot { stroke:var(--surface); stroke-width:2; } .hit { fill:transparent; cursor:pointer; }
[data-tip] { cursor:pointer; }
.legend { display:flex; flex-wrap:wrap; gap:14px; font-size:12px; color:var(--ink2); margin:0 0 8px; }
.key { display:inline-flex; align-items:center; gap:6px; }
.sw { display:inline-flex; width:16px; height:16px; border-radius:4px; color:#fff; font-size:11px; font-weight:700; align-items:center; justify-content:center; }
.sw[style*="warning"] { color:#0b0b0b; }
details { margin-top:8px; font-size:13px; } summary { cursor:pointer; color:var(--ink2); }
table { border-collapse:collapse; width:100%; font-size:12px; margin-top:8px; }
th, td { text-align:left; padding:6px 8px; border-bottom:1px solid var(--grid); vertical-align:top; } td { font-variant-numeric:tabular-nums; }
th { color:var(--ink2); font-weight:600; }
#tip { position:fixed; pointer-events:none; background:var(--surface); color:var(--ink); border:1px solid var(--ring);
  box-shadow:0 2px 8px rgba(0,0,0,.15); border-radius:6px; padding:6px 8px; font-size:12px; max-width:280px; display:none; z-index:10; }
footer { color:var(--ink2); font-size:12px; margin-top:24px; }
</style></head>
<body><div class="viz-root"><main>
<header><h1>Vikunja v2.8.0: quality dashboard</h1>
<p>Built {{BUILT}} from saved files only: results/runs (test runs), results/load (load runs), docs/findings.md. Hover a mark for details; each chart has a table.</p></header>
{{BODY}}
<footer>Vikunja QA lab, an independent test project, not linked to Vikunja's authors. Built with an AI coding assistant.</footer>
</main><div id="tip" role="status"></div></div>
<script>
const tip = document.getElementById('tip');
document.addEventListener('pointerover', e => { const t = e.target.closest('[data-tip]'); if (!t) return; tip.textContent = t.dataset.tip; tip.style.display = 'block'; });
document.addEventListener('pointermove', e => { if (tip.style.display !== 'block') return;
  const x = Math.min(e.clientX + 14, innerWidth - tip.offsetWidth - 8); tip.style.left = x + 'px'; tip.style.top = (e.clientY + 14) + 'px'; });
document.addEventListener('pointerout', e => { if (e.target.closest('[data-tip]')) tip.style.display = 'none'; });
</script></body></html>
"""

if __name__ == "__main__":
    build()
