"""Draw the org map as a standalone HTML org chart.

Usage:
  python3 -B scripts/org_chart.py <audit_folder>

Reads <audit_folder>/03-process/org-map.json (written by the process-org-map agent) and 01-inputs.json, and writes
<audit_folder>/05-output/org-chart.html: one self-contained page (no scripts, no external files) that opens in any
browser and prints on landscape A3 or A4.

Layout: the top person at the top, their direct reports as columns, and everyone below shown as an indented tree
inside each column. Each column has its own colour. Vacant or unfound seats are dashed; uncertain placements
(anything the processor wrote in brackets after a title) are shown as a note on the card. Project team members
and candidates for unnamed people are badged, and a side panel says where the project team sits.

Every reporting line in the org map is inferred, and the page says so at the top. Internal only: never share
the chart with the client.
"""

import argparse
import html
import json
import re
from datetime import date
from pathlib import Path

PALETTE = ["#2f6fb0", "#c2571a", "#2e8b57", "#8a4fb0", "#b0306f", "#6b7a1f", "#1f7a7a", "#8c6d1f", "#5160b5", "#a33a3a"]
CHILD_KEYS = ("reports", "direct_reports", "children")
EMPTY_NAMES = ("vacant", "not found", "unknown", "none", "tbc", "open")


def name_key(name):
    """'Alex J. Pinto' and 'Alex Pinto' both become 'alex pinto'."""
    words = [w for w in re.sub(r"[^\w\s-]", " ", (name or "").lower()).split() if len(w) > 1]
    return f"{words[0]} {words[-1]}" if len(words) >= 2 else " ".join(words)


def first_sentences(text, n=2):
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return " ".join(parts[:n])


def value(field):
    return field.get("value") if isinstance(field, dict) and "value" in field else field


def children(node):
    for key in CHILD_KEYS:
        if isinstance(node.get(key), list):
            return node[key]
    return []


def split_title(title):
    """'Director Digital (Salesforce and web team)' -> ('Director Digital', 'Salesforce and web team')."""
    match = re.match(r"^(.*?)\s*\((.*)\)\s*$", title or "")
    return (match.group(1), match.group(2)) if match else (title or "", "")


def is_empty_seat(name):
    text = (name or "").strip("() ").lower()
    return not text or any(text.startswith(word) for word in EMPTY_NAMES)


def attach_project_team(root, org, inputs):
    """Add each project team member who isn't already in the tree under their likely manager, as unconfirmed."""
    names_in_tree = set()

    def collect(node):
        names_in_tree.add(name_key(node.get("name")))
        for child in children(node):
            collect(child)

    def find(node, name):
        if name_key(node.get("name")) == name:
            return node
        for child in children(node):
            hit = find(child, name)
            if hit:
                return hit
        return None

    collect(root)
    for pos in value(org.get("project_team_position")) or []:
        if not isinstance(pos, dict) or name_key(pos.get("name")) in names_in_tree or name_key(pos.get("name")) not in {name_key(p["name"]) for p in inputs.get("people", [])}:
            continue
        manager = name_key(re.split(r"[,(]", pos.get("likely_manager") or "")[0])
        parent = find(root, manager) if manager else None
        if parent is not None:
            key = next((k for k in CHILD_KEYS if isinstance(parent.get(k), list)), "reports")
            parent.setdefault(key, []).append({"name": pos["name"], "title": f"{split_title(pos.get('title', ''))[0]} (reporting line unconfirmed)",
                                               "_unconfirmed": True})


def card(node, color, badges, level):
    name = node.get("name") or ""
    title, note = split_title(node.get("title") or "")
    empty = is_empty_seat(name)
    classes = "card" + (" empty" if empty else "") + (" top" if level == 0 else "") + (" unconfirmed" if node.get("_unconfirmed") else "")
    shown_name = "Vacant or not found" if empty else name
    badge_html = "".join(f'<span class="badge {kind}">{html.escape(text)}</span>' for kind, text in badges.get(name_key(name), []))
    note_html = f'<div class="note">{html.escape(note)}</div>' if note else ""
    style = f' style="--c:{color}"' if color else ""
    return (f'<div class="{classes}"{style}><div class="name">{html.escape(shown_name)}</div>'
            f'<div class="title">{html.escape(title)}</div>{note_html}{badge_html}</div>')


def subtree(nodes, color, badges, level):
    if not nodes:
        return ""
    items = "".join(f"<li>{card(n, color, badges, level)}{subtree(children(n), color, badges, level + 1)}</li>" for n in nodes)
    return f'<ul class="tree">{items}</ul>'


def build_badges(org, inputs):
    badges = {}
    for person in inputs.get("people", []):
        badges.setdefault(name_key(person["name"]), []).append(("team", "Project team"))
    for entry in value(org.get("unnamed_people")) or []:
        label = entry.get("description") or "unnamed person"
        label = re.sub(r",.*$", "", label)
        for cand in entry.get("candidates") or []:
            rank = cand.get("rank")
            text = f"Candidate #{rank}: {label}" if rank else f"Candidate: {label}"
            badges.setdefault(name_key(cand.get("name")), []).append(("cand", text))
    return badges


def side_panel(org, inputs):
    rows = []
    members = {name_key(p["name"]) for p in inputs.get("people", [])}
    for pos in value(org.get("project_team_position")) or []:
        if isinstance(pos, dict):
            if name_key(pos.get("name")) not in members:
                continue
            manager = pos.get("likely_manager")
            manager_text = f" Likely manager: {html.escape(manager)}." if manager and manager.lower() not in ("unknown", "none") else ""
            rows.append(f"<p><b>{html.escape(pos.get('name', ''))}</b>, {html.escape(split_title(pos.get('title', ''))[0])}<br>"
                        f"{html.escape(pos.get('position', ''))}{manager_text}</p>")
        elif isinstance(pos, str):
            rows.append(f"<p>{html.escape(pos)}</p>")
    for entry in value(org.get("unnamed_people")) or []:
        cands = "; ".join(f"{c.get('name')} ({split_title(c.get('title', ''))[0]})" for c in entry.get("candidates") or [])
        rows.append(f"<p><b>{html.escape(entry.get('description', 'Unnamed'))}</b>: not confirmed. Candidates: {html.escape(cands)}</p>")
    return "".join(rows)


def functions_table(org):
    funcs = value(org.get("functions")) or []
    if not funcs:
        return ""
    rows = []
    for f in sorted(funcs, key=lambda f: -(f.get("count") or 0)):
        leaders = f.get("leaders") or []
        leaders = leaders if isinstance(leaders, list) else [leaders]
        lead = "; ".join((f"{l.get('name')}" if isinstance(l, dict) else str(l)) for l in leaders[:2])
        locs = f.get("locations") or {}
        if isinstance(locs, dict):
            locs = ", ".join(f"{k} {v}" for k, v in list(locs.items())[:3])
        elif isinstance(locs, list):
            locs = ", ".join(f"{x[0]} {x[1]}" if isinstance(x, (list, tuple)) and len(x) == 2 else
                             (f"{x.get('country')} {x.get('count')}" if isinstance(x, dict) else str(x)) for x in locs[:3])
        rows.append(f"<tr><td>{html.escape(f.get('name', ''))}</td><td class='n'>{f.get('count', '')}</td>"
                    f"<td>{html.escape(lead[:90])}</td><td>{html.escape(str(locs))}</td><td class='n'>{f.get('recent_hires', '')}</td></tr>")
    return ("<h2>Functions</h2><table><tr><th>Function</th><th>People</th><th>Leaders</th><th>Main locations</th>"
            "<th>New in role, 12 months</th></tr>" + "".join(rows) + "</table>")


CSS = """
:root { --ink:#1d2430; --muted:#5b6575; --line:#c9d0da; --bg:#f6f7f9; }
* { box-sizing:border-box; }
body { margin:0; padding:28px 32px 40px; font:13px/1.35 -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; color:var(--ink); background:var(--bg); }
header { display:flex; gap:32px; align-items:flex-start; justify-content:space-between; margin-bottom:22px; }
h1 { font-size:20px; margin:0 0 4px; } h2 { font-size:15px; margin:30px 0 10px; }
.sub { color:var(--muted); max-width:760px; }
.warn { display:inline-block; margin-top:8px; padding:4px 8px; border-radius:4px; background:#fff4d6; border:1px solid #f0d58a; font-size:12px; }
aside { background:#fff; border:1px solid var(--line); border-radius:8px; padding:10px 14px; width:380px; font-size:12px; }
aside h3 { margin:2px 0 6px; font-size:13px; } aside p { margin:6px 0; }
.legend { display:flex; gap:14px; flex-wrap:wrap; margin-top:10px; font-size:12px; color:var(--muted); }
.legend span { display:inline-flex; gap:6px; align-items:center; }
.chart { display:flex; flex-direction:column; align-items:center; width:max-content; min-width:100%; }
.root { margin-bottom:0; }
.connector { width:2px; height:18px; background:var(--line); }
.columns { display:flex; gap:14px; align-items:flex-start; position:relative; padding-top:18px; border-top:2px solid var(--line); }
.col { width:236px; position:relative; }
.col.wide { width:486px; }
ul.tree.split { columns:2; column-gap:14px; }
ul.tree.split > li { break-inside:avoid; }
.card.unconfirmed { border-style:dashed; border-left-style:solid; }
.swatch { display:inline-block; width:22px; height:14px; border:1px solid var(--line); border-left:5px solid #2f6fb0; border-radius:3px; background:#fff; }
.swatch.empty { border-style:dashed; border-left:5px dashed #8a94a6; background:#fafafa; }
.col::before { content:""; position:absolute; top:-18px; left:50%; width:2px; height:18px; background:var(--line); }
.card { background:#fff; border:1px solid var(--line); border-left:5px solid var(--c, #8a94a6); border-radius:6px; padding:6px 8px; box-shadow:0 1px 2px rgba(0,0,0,.05); }
.card.top { background:color-mix(in srgb, var(--c, #8a94a6) 9%, #fff); }
.root .card { width:260px; text-align:center; border-left-width:1px; border-top:5px solid #1d2430; }
.card.empty { border-style:dashed; background:#fafafa; color:var(--muted); }
.name { font-weight:600; } .title { color:var(--muted); font-size:12px; }
.note { font-size:11px; font-style:italic; color:#7a6a3a; margin-top:2px; }
.badge { display:inline-block; margin:4px 4px 0 0; padding:1px 6px; border-radius:10px; font-size:10.5px; font-weight:600; }
.badge.team { background:#e3f1e6; color:#1f6a35; border:1px solid #9fd0aa; }
.badge.cand { background:#efe7f8; color:#5b2f8a; border:1px solid #c6aee6; }
ul.tree { list-style:none; margin:0; padding:0 0 0 14px; }
ul.tree li { position:relative; padding:6px 0 0 10px; }
ul.tree li::before { content:""; position:absolute; left:0; top:0; bottom:0; border-left:2px solid var(--line); }
ul.tree li:last-child::before { bottom:auto; height:22px; }
ul.tree li::after { content:""; position:absolute; left:0; top:22px; width:10px; border-top:2px solid var(--line); }
table { border-collapse:collapse; background:#fff; border:1px solid var(--line); font-size:12px; }
th, td { padding:5px 9px; border-bottom:1px solid #e6e9ee; text-align:left; vertical-align:top; } th { background:#eef1f5; }
td.n { text-align:right; }
footer { margin-top:26px; color:var(--muted); font-size:11px; }
@media print { body { background:#fff; padding:10px; } @page { size: A3 landscape; margin: 10mm; } }
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("audit_folder")
    args = parser.parse_args()

    folder = Path(args.audit_folder)
    org = json.loads((folder / "03-process" / "org-map.json").read_text())
    inputs = json.loads((folder / "01-inputs.json").read_text())
    tree = value(org.get("reporting_structure"))
    roots = tree if isinstance(tree, list) else [tree]
    if not roots or not roots[0]:
        raise SystemExit("ERROR org-map.json has no reporting_structure to draw")
    root = roots[0]
    badges = build_badges(org, inputs)
    attach_project_team(root, org, inputs)

    columns = []
    for i, head in enumerate(children(root)):
        color = PALETTE[i % len(PALETTE)]
        kids = children(head)
        wide = len(kids) >= 5
        body = subtree(kids, color, badges, 1).replace('<ul class="tree">', '<ul class="tree split">', 1) if wide else subtree(kids, color, badges, 1)
        columns.append(f'<div class="col{" wide" if wide else ""}">{card(head, color, badges, 0)}{body}</div>')

    company = inputs.get("company_name", "Company")
    coverage = value(org.get("coverage")) or ""
    coverage = coverage if isinstance(coverage, str) else json.dumps(coverage)
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>{html.escape(company)}: org chart (internal)</title><style>{CSS}</style></head>
<body>
<header>
  <div>
    <h1>{html.escape(company)}: likely org chart</h1>
    <div class="sub">{html.escape(first_sentences(coverage))}</div>
    <div class="warn">Every reporting line is inferred from titles, seniority and location. No source shows who reports to whom. Internal only: don't share with the client.</div>
    <div class="legend">
      <span><span class="swatch"></span> person, coloured by branch</span>
      <span><span class="swatch empty"></span> seat vacant or not found, or line unconfirmed</span>
      <span><span class="note">italic</span> placement note</span>
      <span><span class="badge team">Project team</span></span>
      <span><span class="badge cand">Candidate</span> for an unnamed project member</span>
    </div>
  </div>
  <aside><h3>Where the project team sits</h3>{side_panel(org, inputs) or '<p>No project team position recorded.</p>'}</aside>
</header>
<div class="chart">
  <div class="root">{card(root, None, badges, 0)}</div>
  <div class="connector"></div>
  <div class="columns">{''.join(columns)}</div>
</div>
{functions_table(org)}
<footer>Drawn {date.today().isoformat()} from 03-process/org-map.json by scripts/org_chart.py. Shown down to team-lead level; team members are counted in the functions table, not placed.</footer>
</body></html>
"""
    out = folder / "05-output"
    out.mkdir(parents=True, exist_ok=True)
    path = out / "org-chart.html"
    path.write_text(page)
    print(f"WROTE {path} ({len(columns)} branches under {root.get('name')})")


if __name__ == "__main__":
    main()
