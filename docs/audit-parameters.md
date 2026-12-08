# Audit parameters

Source of truth for what the workflow collects and produces. Written by Vikrant; the nesting was reconstructed from a pasted copy that lost its indentation.

Abbreviations: TG = target group, JTBD = jobs to be done, R&R = roles and responsibilities, SOTU = State of the Union.

## Step 1: Before the first call

### Inputs

- Company name
- Company domain
- Company LinkedIn URL
- Names and LinkedIn profile URLs of the people who are part of the project
- Anyone known to be on the project but not yet named (such as "her manager"), so the org map can suggest who it might be

### Internal research

**Website**

- What the company does: products, services, solutions
- The company's own size, industry, stage and geography
- Who they sell to: types of companies (the LLM's understanding of their company ICP)
- What their ICP is: job titles
- Their ICP's JTBD related to the client's product or service

**LinkedIn**

- Company post analysis
- Company insights: headcount over time and by function, senior hires, job openings (LinkedIn Premium data, via RapidAPI; often empty)
- Open roles
- Growth
- Current employee structure: number of marketing and sales people and their job titles, used to infer the motion they're probably running
- Org map: every current employee found, grouped into functions and teams, with leaders, locations, recent hiring and a likely reporting structure (inferred; added 2026-12-08 at Vikrant's request). Internal only.
- Key stakeholders' LinkedIn posts

**Annual reports and financial statements** (added 2026-12-08)

- Audited revenue, profit and cost lines, headcount, stated priorities and targets, named risks, leadership changes, from the company's own report, its owner's report or a company registry

**Web (internet search)**

- Events
- News
- Press releases: product launches, hiring, funding, expansion
- Business model: sales-led, PLG, both, or partnership-driven
- Website traffic

**Who we're talking to from the team**

- LinkedIn profile research
- Career trajectory
- Time in role
- R&R
- LinkedIn posts

### Audit document (shared before the first call)

Its questions section is Bootprint's GTM System Audit intake (Step 1), the form already shared with teams, kept question for question in `templates/client-doc.md` and pre-filled from the research where possible (added 2026-12-08 at Vikrant's request). Its sections: goals and context, customers (ICP, personas, pain, signals), pricing, channels (with a per-channel table and follow-up questions), funnel and metrics, tooling, the team's perspective, and anything we missed.

Created from the fields above to confirm their ICP, TG and so on. The client is asked to comment on the doc with corrections, suggestions and additional information.

Fields and questions to better understand:

- Why they win, how competitive the space is, and their USP
- The team's goals
- What they've already done in this direction, and why
- Their dream projects that would help achieve these goals, and why
- SOTU
  - Pipeline split: inbound, outbound, partnerships, etc.
  - Current initiatives, projects and workflows
- Small wins that would bring outsized returns, and the blockers to achieving them

The audit document has three jobs:

1. Confirm our understanding of their business and capture their goals.
2. Understand what they've already done to achieve these goals.
3. Map out:
   - Dream workflows and how they impact the business
   - Current blockers to these outcomes (the pain points they want to address by engaging)
   - Current tech stack

Additional aspect to explore: beyond what they've mentioned in the document, what other projects might be worth exploring?

## Step 2: The first call

1. Spend 10 minutes addressing any clarifications in the document.
2. Align on SOTU and clarification questions.
3. Present their dream projects and our recommended projects.
4. Stack-rank the projects by intensity of impact.
