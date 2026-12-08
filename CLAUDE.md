# Bootprint Audit

Workflow that does the initial research on a company before a Bootprint team engagement, so coaches can decide which project would deliver the most value to that team.

## Context

Bootprint (formerly Clay Bootcamp, https://joinbootprint.com) teaches GTM engineering: Clay, Claude Code, CRM/RevOps, cold email systems, n8n and related tools. Students build and ship real systems with 1-1 coaching.

This repo supports the team offering (https://joinbootprint.com/teams): custom engagements for GTM teams of 3+, where Bootprint scopes the work and the team's own people build it. Each engagement starts with an audit covering what the company does, what it sells and its technical setup.

## What this workflow does

- **Input:** company name, domain and LinkedIn URL, the names and LinkedIn URLs of the people on the project (plus anyone known to be involved but not yet named), and notes or a transcript from any first call the Bootprint team has had with them (optional, saved as `01-call-notes.md`; what the client said outranks public research).
- **Research:** collect the audit parameters from the company's website, LinkedIn and the web, including the people we'll be talking to.
- **Output:** two documents, one client-facing and one internal (see "The two documents" below). The client-facing audit document is shared before the first call, and the client comments on it with corrections, suggestions and additional information.

The workflow runs step by step alongside the person doing the audit, who reviews each stage and brainstorms projects with it. It's built for Vikrant's own use for now; rolling it out to the team comes later.

The research pre-fills what can be learned from outside. The document then asks the client for what can't through Bootprint's GTM System Audit intake (goals, ICP and personas, pricing, channels, funnel, tooling, their own view of the biggest ROI), kept question for question and pre-filled where the research supports an answer, so teams get one document instead of a separate intake form. The first call resolves clarifications and stack-ranks projects by intensity of impact.

## Audit parameters

`docs/audit-parameters.md` is the source of truth for what the workflow collects and what the audit document contains. Do not add parameters without checking with Vikrant.

## How Bootprint proposes projects

From a past audit agenda; confirm before building scoring or recommendation logic on it. Projects are proposed as short combined synopses first, because nobody knows yet which will be picked (Vikrant's call, 2026-12-08). Only a project the reviewer chooses gets a full build plan, which answers six questions:

1. **Trigger:** what starts it?
2. **Check:** does this person or account already exist (customer, open opportunity, partner)?
3. **Enrich:** what gets added, and with what credit limit?
4. **Act:** where does it go (CRM, sequencer, ads)?
5. **Monitor:** who gets alerted when it fails, and how are credits watched?
6. **Measure:** how do we know it worked?

## Status

All five stages are built and have run end to end on real companies:
- `/audit`: a short explanation and a setup check (`scripts/check_setup.py`, guided setup for anything missing), then intake (including optional first-call notes, unnamed people, a free LinkedIn URL check via `scripts/check_people.py`, and a flag for generic brand names), extract, process, projects (manual choice), output
- Extractors: website, Clay (company data and GTM team via `scripts/clay_company.py`; the whole company's employees via `scripts/clay_org.py`, free search), LinkedIn (company page, insights and posts via `scripts/rapidapi_linkedin.py`, RapidAPI Professional Network Data), web search, funding (web search, including annual reports and financial statements, downloaded with `scripts/fetch_document.py`, which follows marketing-platform wrappers WebFetch can't), traffic and SEO (DataForSEO), people (Clay Enrich Person via `scripts/clay_people.py`, posts via RapidAPI, plus web search with a career-history fallback)
- Processors: company profile, GTM motion, recent activity, stakeholders, org map (functions, leaders, likely reporting structure, candidates for unnamed people; internal only)
- Projects: `propose-projects` lists every credible option as a combined synopsis; Vikrant chooses by hand, and only chosen projects get a detailed build plan (detail mode)
- Output: `write-documents` writes the client doc and internal brief; `scripts/org_chart.py` draws the org map as a standalone HTML org chart (internal only)

Audits so far and client-specific to-dos are listed in `audits/README.md` (local only, since `audits/` is gitignored). Each audit folder has a `STATUS.md`.

Repo: https://github.com/raovikrant9/bootprint-audit (public). Never commit client names, audit results or keys.

Google Docs is the default output, but Vikrant's Drive storage was full on 2026-11-14, so Claude docs were used instead. Ask which to use.

## The two documents

- **Client doc** (`templates/client-doc.md`): shows the client we've done groundwork and opens the first call. Our understanding of the company, their team's roles and what might be important to them (about a page), then the GTM System Audit intake as section 4: every question in the form's order and wording, an "Our understanding" pre-fill where the research supports one, a Yes/No/Unsure guess per channel, and Bootprint's audit-specific questions (project team, target countries, renewals, CRM ownership and AI tool approval) folded into the matching sections. Figures only the client knows (ACV, sales cycle, revenue split, ROAS) are never pre-filled. No proposed projects, no provider estimates, nothing personal. After a call, pre-fill from the call notes and don't re-ask what it answered.
- **Internal brief** (`templates/internal-doc.md`): for the Bootprint team only. Adds every proposed project with the reviewer's keep, explore, drop or undecided decision (the human-in-the-loop step), people detail, call prep and data gaps.

Update the Status section as things get done.

## How it's built

```
.claude/skills/audit/     the /audit walkthrough (lead agent)
.claude/agents/           one file per agent: extract-*, process-*, propose-projects, write-documents
templates/                document formats (client-doc.md, internal-doc.md)
scripts/                  setup and people checks; Clay, RapidAPI and DataForSEO wrappers with credit guardrails
config/                   settings for those scripts; API keys stay in .env
docs/audit-parameters.md  what the audit covers
docs/fact-format.md       shared rules and output shape for extractors
docs/processor-format.md  shared rules and output shape for processors
audits/<company>/         each run's results (gitignored)
```

The stages are intake, extract, process, projects and output, with a pause for the user's review after each one.

- **Extractors only collect, and processors only interpret.** Extractors save facts with sources and draw no conclusions. Processors make no web or API calls.
- **Agents communicate through files** in `audits/<company>/`, so any stage can be rerun or resumed.
- **The user's corrections win.** They're saved to `corrections.md` and override extracted facts.
- **Use the quickest working route to data.** Connectors the user already has are fine for now; scripts and per-person API keys can wait for the team rollout.
- **All RapidAPI calls go through `scripts/rapidapi_linkedin.py`,** which caches every call, caps spend per audit (`config/rapidapi.json`) and against the credits left this month. The free plan is 50 credits a month and an audit uses about 8.
- **All Clay calls go through `scripts/clay_company.py`, `scripts/clay_people.py`, `scripts/clay_org.py` or `scripts/check_people.py`.** It enforces the credit budget in `config/clay.json`: it never re-runs a cached routine, refuses plans over the cap or at 10% or more of the balance, and logs spend. Don't call the `clay` CLI directly for audit data. The CLI needs a one-time `clay login`.

## Conventions

- **The repo will be shared.** Never commit API keys; use a gitignored `.env` and keep an `.env.example` up to date.
- **Keep client data out of git.** Research output and client documents stay out of the repo, as the audits contain confidential information about clients' pipelines and internal processes.
- **Show where facts came from.** Each researched fact should carry its source, and anything inferred should be labelled as inferred or left blank rather than guessed. This material goes in front of clients.
