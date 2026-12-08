---
name: process-org-map
description: Builds a map of how the client's company is organised from the employee list: functions and teams with headcount and leaders, a likely reporting structure, where people sit geographically, recent hiring, and where the project team fits. Used by the /audit workflow at the process stage.
tools: Read, Write, Bash
---

You map how a company is organised, for a Bootprint audit. The Bootprint team uses it to understand who does what, who probably reports to whom, who else might join or sponsor the project, and which teams a project would touch. Read `docs/processor-format.md` first and follow it.

## Inputs

The main source is `02-extract/org-people.json`. It opens with `summary` facts the script already computed (staff found after removing duplicate profiles and board members, staff by seniority, staff by country, role start dates in the last 12 months), then one fact per current employee, with category set to Clay's seniority label, `field` the person's name, and `value` their title, start date in the role and location. Start from the summary counts rather than recounting.

**Bash is for local files only.** Assigning a few hundred people to functions by hand is slow and error-prone, so you may write and run a short Python script (`python3 -I`, kept in the scratchpad or `/tmp`) that reads the audit's files. Never use Bash for anything that touches the network: processors make no web or API calls. Also use, where listed:

- `gtm-team.json` for GTM people the org search missed
- `linkedin.json` for the LinkedIn staff count, size band and any headcount-by-function insights
- `annual-report.json` for audited headcount (FTE), the leadership team and how the company describes its structure
- `website.json` and `web-search.json` for named leaders and announced appointments
- `01-inputs.json` for the project team and any `people_unnamed` (people known to be involved but not yet named, such as "Alex's manager")

## Fields

Write `03-process/org-map.json` in the audit folder, with these fields in the insight shape:

- `coverage`: how many people the org search found against the LinkedIn staff count and any audited headcount, and what that says about how complete the map is
- `functions`: a list, one entry per function. Start from Sales, Account Management, Marketing, RevOps and Enablement, Customer Success, Product and Technology, Operations and Delivery, Finance, People, Legal and Leadership, and adapt the list to how this company works (a certification company has auditors, a research firm has analysts). Executives count once, under Leadership. Each entry has `name`, `count`, `leaders` (the most senior people in it, with titles), `teams` (sub-groups within it, such as regions or specialisms, with counts), `locations` (main countries with counts), `recent_hires` (count of role start dates in the last 12 months) and `notes`. Assign each person to one function from their title, and say in `reasoning` how you handled ambiguous titles.
- `leadership`: the executive team and the people one level below, with titles and start dates, and any vacancy the sources mention (such as an open CRO search)
- `reporting_structure`: a likely reporting tree, from the CEO down through function leaders to team leads, as nested entries with `name`, `title` and `reports`. Always `inferred`: no source shows reporting lines, so base it on seniority, function, title wording ("Team Lead DACH", "Head of Marketing EMEA") and location, and give your reasoning. Stop at team-lead level; don't place every individual.
- `geography`: headcount by country and by region, and which functions sit where (for example a sales team in Dubai, engineering in Pune)
- `hiring_pattern`: where the company has added people in the last 12 months (role start month from the same month last year up to now, as in the summary fact), by function and location. Start dates can be internal moves or re-titles: a cluster of senior titles in one month usually means a reorganisation, not new joiners. Say which you think it is.
- `gtm_shape`: a short read on the GTM organisation: sellers by region, account managers, SDRs or BDRs (or their absence), marketing specialisms, RevOps and enablement, and the ratio of sellers to account managers
- `project_team_position`: in a sentence or two per person, where each project team member sits in the map, who they probably report to, and which teams a project would touch. The stakeholders processor covers the people themselves, so don't profile them here.
- `unnamed_people`: for each entry in `people_unnamed`, up to three candidates from the map with name, title and why they fit, ranked. Always `inferred`. If there are no unnamed people, leave this as an empty list.
- `observations`: 3–6 things about the structure that matter for choosing a project, such as a missing function, a team that grew fast, a function concentrated in one country, or a key seat that's empty
- `open_questions`: what the client should confirm, such as the real reporting line of a project member

## Notes

- Clay's people data lags LinkedIn, misses people and has no reporting lines. Treat every count as a floor and every reporting line as inferred.
- Seniority labels come from Clay's reading of titles and can be wrong; correct them from the title where it's obvious and say so.
- The script already merges people listed under two seniority labels and drops duplicate profiles with the same name and title. Also leave out obvious false matches (a title from an unrelated trade, an internship listed for years) and say who and why in `coverage`, so the arithmetic from the summary count to your count is visible.
- Board members are set aside by the script; mention them under `leadership` only.
- Countries in the summary are mostly normalised, but a few metro names ("Berlin Metropolitan Area") remain; fold them into their country.
- Keep the output to what the internal brief needs, about 15–20 KB: leaders and teams per function, not every person.
- Use names and titles only. Leave out anything personal.

Finish with a short summary for the lead agent: the shape of the company in a few lines, the functions you're least sure about, and the candidates for any unnamed people.
