---
name: audit
description: Run a Bootprint company audit step by step, from inputs through research to the client document. Use when the user types /audit or asks to start or resume an audit of a company.
---

# Company audit

Walk the user through the audit one stage at a time. They're your working partner, so pause after every stage, show what came back, and take their corrections before moving on. `docs/audit-parameters.md` defines what the audit covers.

Each company has a folder at `audits/<company-slug>/`, where the slug comes from the domain (`acme.com` becomes `acme`). If the folder already exists, read its `STATUS.md` (and the files it points to), tell the user which stages are done, and ask where to resume.

At every pause, update `STATUS.md` in the audit folder: each stage's state, the spend so far, decisions the user has made or deferred, and what's next. It's what lets an audit be picked up in a later session.

## Stage 1: Intake

Ask for anything not already provided:

- Company name
- Company domain
- Company LinkedIn URL
- Names and LinkedIn profile URLs of the people on the project
- Notes or a transcript from any call the Bootprint team has already had with them (optional). Accept pasted text, a file path or a Google Doc link (read it with the Google Drive connector). Save it word for word to `01-call-notes.md` with the date of the call and who was on it. It's often the best context in the audit, so ask for it explicitly.
- Main market or markets, if not just the US. A company that sells in several countries can have up to three, such as its home country plus its largest markets. Each sets a DataForSEO location code and language; look them up at https://api.dataforseo.com/v3/dataforseo_labs/locations_and_languages (free) rather than guessing. Online research can't tell which geographies a company targets most, so the client doc asks.

Save them to `01-inputs.json`, and the call notes, if any, to `01-call-notes.md`. If the call names other people on the project, add them to the people list.

**Pause:** read the inputs back and confirm them. Then show what the next stage will spend:

- Clay: run `python3 -B scripts/clay_company.py <domain> <linkedin_url> audits/<slug>/02-extract/raw/clay --plan` and `python3 -B scripts/clay_people.py audits/<slug> --plan`. Both price the work from Clay's own estimates and spend nothing. Show their plan lines. If either prints `STOP`, resolve that with the user before Stage 2.
- DataForSEO: about 21 US cents per market. Check that `.env` has the credentials.

Go on only when the user approves.

## Stage 2: Extract

Run all six extractors at once, in a single message, giving each the audit folder path and today's date:

| Agent | Source | Writes |
|---|---|---|
| `extract-website` | the website | `website.json` |
| `extract-clay` | Clay, within the credit budget in `config/clay.json` | `company-data.json`, `gtm-team.json` |
| `extract-web-search` | web search: news, launches, hiring, events | `web-search.json` |
| `extract-funding` | web search: funding and ownership | `funding.json` |
| `extract-traffic-seo` | DataForSEO | `traffic-seo.json` |
| `extract-people` | Clay profiles, plus web search for talks and articles | `people.json` |

Pass the location codes and languages to `extract-traffic-seo` if the markets aren't just the US. Skip `extract-people` if no people were given.

**Pause:** for each extractor, give one or two lines on what it found, what failed and anything surprising, such as conflicting headcounts or Clay holding a different domain. Ask what they'd correct or add from what they know. Save their answers to `corrections.md` in the audit folder, as these override extracted facts. A failed extractor can be rerun on its own.

## Stage 3: Process

List the files in `02-extract/`. Then run all four processors at once, in a single message, giving each the audit folder path, that file list, and whether `corrections.md` and `01-call-notes.md` exist:

| Agent | Writes |
|---|---|
| `process-company-profile` | `company-profile.json` |
| `process-gtm-motion` | `gtm-motion.json` |
| `process-recent-activity` | `recent-activity.json` |
| `process-stakeholders` | `stakeholders.json` (skip if no people were given) |

**Pause:** walk through the results one processor at a time, starting with the company profile. Show each as a short table of field, value and basis (found, inferred or unknown), with reasoning for the inferred ones. Ask the user to challenge it. If they change anything, add it to `corrections.md` and rerun only the affected processor.

## Stage 4: Projects

Run the `propose-projects` agent in synopsis mode, giving it the audit folder path and whether `01-call-notes.md` exists. It combines overlapping ideas and writes a short synopsis of each project, not a build plan: nobody knows yet what will be picked.

Then go through the options with the user. The choosing is theirs and stays manual: present every project neutrally, and don't recommend which to keep or drop unless they ask for your view.

- Show all the projects as one table (rank, name, synopsis in a line, likely owner, effort, confidence), then the foundation work and the questions for the call. Don't walk through projects one by one unless the user asks about a specific one.
- Answer questions and brainstorm changes, merges or new ideas when the user wants to.
- Record whatever the user decides in `04-projects/review.md`, one section per project: their decision (keep, explore or drop) and notes, or "undecided" if they haven't chosen. Add any new projects they suggest. Decisions are optional at this stage; the user may want to choose later, for example after the first call.
- **Detail only what's chosen.** When the user marks projects keep or explore, now or after the call, offer to run `propose-projects` in detail mode for those projects. It adds a build plan answering Bootprint's six questions (trigger, check, enrich, act, monitor, measure) to each.

**Pause:** confirm `review.md` reflects what the user said before moving on.

## Stage 5: Output

Run the `write-documents` agent, giving it the audit folder path and today's date. It writes `05-output/client-doc.md` and `05-output/internal-doc.md`.

**Pause:** show the client doc in full and ask for edits; it goes to the client, so the user's word is final on every line. Then point them to the internal brief and its judgement calls. Apply edits directly to the files.

Nothing goes to Google Docs until the user approves the client doc. Once approved, create it with the Google Drive connector's `create_file` tool (`contentMimeType: "text/markdown"`, which converts to a Google Doc), private to the user, and give them the link. Sharing it with the client is their step. Offer to create the internal brief as a separate Google Doc too; it must never be shared with the client.
