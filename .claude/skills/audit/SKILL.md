---
name: audit
description: Run a Bootprint company audit step by step, from inputs through research to the client document. Use when the user types /audit or asks to start or resume an audit of a company.
---

# Company audit

Walk the user through the audit one stage at a time. They're your working partner, so pause after every stage, show what came back, and take their corrections before moving on. `docs/audit-parameters.md` defines what the audit covers.

Each company has a folder at `audits/<company-slug>/`, where the slug comes from the domain (`acme.com` becomes `acme`). If the folder already exists, read its `STATUS.md` (and the files it points to), tell the user which stages are done, and ask where to resume.

At every pause, update `STATUS.md` in the audit folder: each stage's state, the spend so far, decisions the user has made or deferred, and what's next. It's what lets an audit be picked up in a later session.

## Start: explain, then check the setup

**For a new audit, open with this short explanation** in your own words (skip it when resuming one):

> This workflow researches a company before a Bootprint team engagement. It runs in five steps, and I'll stop after each one so you can check and correct what came back:
> 1. **Intake:** you give me the company, the people on the project and any call notes.
> 2. **Research:** seven agents collect facts from the website, Clay, LinkedIn, web search, funding and annual reports, and search data.
> 3. **Findings:** five agents turn those facts into a company profile, GTM motion, recent activity, people profiles and an org map.
> 4. **Projects:** a list of possible projects as short summaries, for you to choose from.
> 5. **Documents:** a client doc to share before the first call, and an internal brief for the Bootprint team.
>
> Paid tools only run after you've seen what they'll cost.

**Then check the setup**, every time, before intake:

```
python3 -B scripts/check_setup.py
```

It spends nothing and prints one line per tool: `OK`, `WARN` or `MISS`.

- **Everything OK:** say so in one line and go to intake.
- **Any `MISS`:** walk the user through setup **one tool at a time**, in this order, waiting for them to finish each before moving on. For each tool, say in a sentence what it's used for in the audit, give the exact steps, then rerun the check.
  1. **`.env`:** `cp .env.example .env`. Keys go in this file, which is never committed.
  2. **Clay CLI** (company data, the GTM team and the org map, person profiles): install it (the `clay:setup` skill does this), then `! clay login` in the prompt, which opens a browser to sign in. Confirm with `clay whoami`.
  3. **DataForSEO** (search traffic, keywords and competitors, about $0.21 per market): create an account at https://dataforseo.com, add a small balance, copy the API login and API password from https://app.dataforseo.com/api-access into `DATAFORSEO_LOGIN` and `DATAFORSEO_PASSWORD`. The API password differs from the account password.
  4. **RapidAPI** (LinkedIn company page, insights, company posts and people's posts, about 8 credits per audit): sign up at https://rapidapi.com, subscribe to the free Basic plan of Professional Network Data at https://rapidapi.com/rockapis-rockapis-default/api/professional-network-data (50 credits a month), then copy the key from https://rapidapi.com/developer/apps into `RAPIDAPI_KEY`.
  5. **Publishing** (optional): the client doc can go to Google Docs (Google Drive connector) or Claude Docs. Check which connector is available when you reach Stage 5; nothing is needed now.
- **Any `WARN`:** explain what it means for this audit (for example, "Clay's action balance is 0, so company enrichment, tech stack, jobs and person profiles will be refused; people searches and the org map still work") and ask whether to fix it first or carry on with partial data.

Never ask the user to paste keys into the chat. They edit `.env` themselves.

## Stage 1: Intake

Ask for anything not already provided:

- Company name
- Company domain
- Company LinkedIn URL
- Names and LinkedIn profile URLs of the people on the project
- Anyone known to be involved but not named yet, such as "her manager" or "someone from sales ops". Record them in `people_unnamed` as `{"description": "Alex's manager", "relation_to": "Alex Pinto"}`; the org map suggests candidates.
- Notes or a transcript from any call the Bootprint team has already had with them (optional). Accept pasted text, a file path or a Google Doc link (read it with the Google Drive connector). Save it word for word to `01-call-notes.md` with the date of the call and who was on it. It's often the best context in the audit, so ask for it explicitly.
- Main market or markets, if not just the US. A company that sells in several countries can have up to three, such as its home country plus its largest markets. Each sets a DataForSEO location code and language; look them up at https://api.dataforseo.com/v3/dataforseo_labs/locations_and_languages (free) rather than guessing. Online research can't tell which geographies a company targets most, so the client doc asks.

Also decide, without asking, whether the company's name is a **generic phrase** people search for anyway (such as "Best Buy" or "General Assembly"). If it is, set `brand_generic: true` so the SEO agent labels the brand split low-confidence, and mention it when reading the inputs back.

Save them to `01-inputs.json` (`company_name`, `company_domain`, `company_linkedin_url`, `people`, `people_unnamed`, `brand_generic`, `main_markets`), and the call notes, if any, to `01-call-notes.md`. If the call names other people on the project, add them to the people list.

**Check the LinkedIn URLs** (free): `python3 -B scripts/check_people.py audits/<slug>`. It looks each person up in Clay's people data. On `MISMATCH`, show both URLs and ask which is right before any paid enrichment; the URL the user copied from LinkedIn is usually current, and Clay's may be older. On `NOT FOUND`, carry on: Clay misses people.

**Pause:** read the inputs back and confirm them. Then show what the next stage will spend:

- Clay: run `python3 -B scripts/clay_company.py <domain> <linkedin_url> audits/<slug>/02-extract/raw/clay --plan` and `python3 -B scripts/clay_people.py audits/<slug> --plan`. Both price the work from Clay's own estimates and spend nothing. Show their plan lines. If either prints `STOP`, resolve that with the user before Stage 2.
- RapidAPI: run `python3 -B scripts/rapidapi_linkedin.py audits/<slug> --company --plan` and `... --people --plan`. They print the credits each call costs (about 7 for the company, 1 per person) and the credits left this month.
- DataForSEO: about 21 US cents per market.
- The org map uses Clay's free people search: no credits.

Go on only when the user approves.

## Stage 2: Extract

Run all seven extractors at once, in a single message, giving each the audit folder path and today's date:

| Agent | Source | Writes |
|---|---|---|
| `extract-website` | the website | `website.json` |
| `extract-clay` | Clay, within the credit budget in `config/clay.json`, plus the free org search | `company-data.json`, `gtm-team.json`, `org-people.json` |
| `extract-linkedin` | RapidAPI: LinkedIn page, insights and company posts | `linkedin.json` |
| `extract-web-search` | web search: news, launches, hiring, events | `web-search.json` |
| `extract-funding` | web search: funding, ownership and annual reports | `funding.json`, `annual-report.json` |
| `extract-traffic-seo` | DataForSEO | `traffic-seo.json` |
| `extract-people` | Clay profiles, RapidAPI posts, plus web search for career history, talks and articles | `people.json` |

Pass the location codes and languages to `extract-traffic-seo` if the markets aren't just the US. Skip `extract-people` if no people were given.

**Pause:** for each extractor, give one or two lines on what it found, what failed and anything surprising, such as conflicting headcounts or Clay holding a different domain. Ask what they'd correct or add from what they know. Save their answers to `corrections.md` in the audit folder, as these override extracted facts. A failed extractor can be rerun on its own.

## Stage 3: Process

List the files in `02-extract/`. Then run all five processors at once, in a single message, giving each the audit folder path, that file list, and whether `corrections.md` and `01-call-notes.md` exist:

| Agent | Writes |
|---|---|
| `process-company-profile` | `company-profile.json` |
| `process-gtm-motion` | `gtm-motion.json` |
| `process-recent-activity` | `recent-activity.json` |
| `process-stakeholders` | `stakeholders.json` (skip if no people were given) |
| `process-org-map` | `org-map.json` (skip if `org-people.json` is missing or empty) |

**Pause:** walk through the results one processor at a time, starting with the company profile and ending with the org map (show its likely reporting tree, the functions table and any candidates for unnamed people). Show each as a short table of field, value and basis (found, inferred or unknown), with reasoning for the inferred ones. Ask the user to challenge it. If they change anything, add it to `corrections.md` and rerun only the affected processor.

## Stage 4: Projects

Run the `propose-projects` agent in synopsis mode, giving it the audit folder path and whether `01-call-notes.md` exists. It combines overlapping ideas and writes a short synopsis of each project, not a build plan: nobody knows yet what will be picked.

Then go through the options with the user. The choosing is theirs and stays manual: present every project neutrally, and don't recommend which to keep or drop unless they ask for your view.

- Show all the projects as one table (rank, name, synopsis in a line, likely owner, effort, confidence), then the foundation work and the questions for the call. Don't walk through projects one by one unless the user asks about a specific one.
- Answer questions and brainstorm changes, merges or new ideas when the user wants to.
- Record whatever the user decides in `04-projects/review.md`, one section per project: their decision (keep, explore or drop) and notes, or "undecided" if they haven't chosen. Add any new projects they suggest. Decisions are optional at this stage; the user may want to choose later, for example after the first call.
- **Detail only what's chosen.** When the user marks projects keep or explore, now or after the call, offer to run `propose-projects` in detail mode for those projects. It adds a build plan answering Bootprint's six questions (trigger, check, enrich, act, monitor, measure) to each.

**Pause:** confirm `review.md` reflects what the user said before moving on.

## Stage 5: Output

Run the `write-documents` agent, giving it the audit folder path and today's date. It writes `05-output/client-doc.md` and `05-output/internal-doc.md`. If `03-process/org-map.json` exists, also draw the org chart (free, local):

```
python3 -B scripts/org_chart.py audits/<slug>
```

It writes `05-output/org-chart.html`, a standalone page with the likely reporting structure, project team and manager candidates badged, and the functions table. Open it for the user with `open <path>`. It's internal only, like the brief.

**Pause:** show the client doc in full and ask for edits; it goes to the client, so the user's word is final on every line. Then point them to the internal brief and its judgement calls. Apply edits directly to the files.

Nothing is published until the user approves the client doc. Then ask where it should go: Google Docs or Claude Docs. For Google Docs, create it with the Google Drive connector's `create_file` tool (`contentMimeType: "text/markdown"`, which converts to a Google Doc), private to the user, and give them the link. Sharing it with the client is their step. Offer to create the internal brief as a separate Google Doc too; it must never be shared with the client.
