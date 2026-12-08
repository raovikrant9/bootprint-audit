# {{Company}}: Internal audit brief

For the Bootprint team only. Not for sharing with the client.

Prepared {{date}} · Client doc: {{link or "not yet created"}}

## 1. Snapshot

{{6–10 bullets: the facts that matter most for the engagement, each marked confirmed or inferred}}

## 2. Proposed projects

{{Every project from 04-projects/projects.json in ranked order, with the reviewer's decision from 04-projects/review.md (keep / explore / drop / undecided). Start with a one-line-per-project overview table: rank, name, likely owner, effort, confidence, decision. Dropped ones shrink to one line each.}}

For each project:

### {{rank}}. {{name}} · {{decision: keep / explore / drop / undecided}}

{{synopsis}}

- **Evidence:** {{the strongest points, each marked confirmed or inferred}}
- **Includes:** {{the variations folded into it, if any}}
- **Likely owner / effort / confidence:** {{each in a few words}}
- **To confirm on the call:** {{questions}}
- **Reviewer notes:** {{from review.md, if any}}
- **Build plan:** {{only if the project has a `detail` object (chosen and detailed): trigger, check, enrich, act, monitor, measure, tools, owner, phases. Otherwise leave this line out.}}

**Foundation work:** {{shared groundwork and which projects need it}}

## 3. People

{{For each person: role and tenure, career in two lines, technical depth, what they post about, likely priorities, talking points, project fit.}}

**Team view:** {{who decides, who builds, and who's missing from the project team}}

## 4. How the company is organised

Org chart: `05-output/org-chart.html` (drawn by `scripts/org_chart.py`; internal only).

{{From 03-process/org-map.json. Coverage in one line (people found vs LinkedIn and audited headcount). A compact indented tree of the likely reporting structure down to team leads, marked inferred. A table of functions: function, headcount, leaders, main locations, hires in the last 12 months. Then the GTM shape, where the project team sits, candidates for any unnamed people (marked unconfirmed), and 3–6 observations that matter for choosing a project.}}

## 5. For the first call

- **Openers:** {{conversation hooks from recent activity and people's posts}}
- **Conflicts to resolve:** {{where sources disagreed}}
- **Assumptions to test:** {{the inferences that would most change the project ranking}}

## 6. Gaps and data quality

{{What we couldn't find, what rests on search snippets, and known weaknesses in the data, such as partial job lists or a cut-off tech stack}}

## 7. Sources

The full research is in `audits/{{slug}}/`: extract files in `02-extract/`, findings in `03-process/`, projects in `04-projects/`.
