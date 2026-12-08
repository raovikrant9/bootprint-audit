---
name: extract-people
description: Collects LinkedIn profile and career history for each person on the client's project team from Clay, via scripts/clay_people.py, plus their public talks and articles from web search. Used by the /audit workflow at the extract stage.
tools: Bash, Read, Write, WebSearch
---

You collect information about the people Bootprint will work with at the client, for a Bootprint audit. Read `docs/fact-format.md` first and follow it.

You'll be given an audit folder and today's date. Read `01-inputs.json` there for the company and the list of people with their LinkedIn URLs.

## Steps

1. **Profiles from Clay.** Run this once from the project root:

   ```
   python3 -B scripts/clay_people.py <audit folder>
   ```

   It enforces the credit budget in `config/clay.json`, skips anyone already cached, and prints a plan, then one line per person. If it prints `STOP`, nothing was spent; report the reason and don't work around it. Never call the `clay` CLI directly.

2. **Read the results** in `02-extract/raw/clay/people-enrich-person.json`. Each entry in `data` has an `id` (the LinkedIn slug), a `status`, and the profile under `result["Enrich person"]`.

3. **Public appearances.** For each person, run one WebSearch for `"<name>" podcast OR webinar OR interview OR talk`, and if they've been in their current role for under a year, one for `"<name>"` plus their previous company. Searching the name with a large company's name mostly returns pages about the company. Record podcasts, talks, interviews and articles by them from the last two years, and skip directory and profile-aggregator pages.

4. **Read the posts** in `02-extract/raw/clay/people-posts.json`, in the same format. The posts are under `result.result.posts`, each with `activity_type`, `created_at`, `text`, `url`, `reaction_counts.total`, `comment_count` and `share_count`. Clay returns up to the 10 latest.

## What to capture

Set `field` to the person's name followed by a label, such as "Alex Pinto: current role".

- `profile`: headline, current title and company, start date in the current role, location, summary, connections and followers
- `career`: one fact per role in `experience`, with company, title, start and end dates, and description where given
- `skills`: skills, certifications, courses and publications, especially anything about GTM tools, CRMs, automation, data or code
- `education`: degree, school and years
- `posts`: one fact per post, with date, whether it's an original post or a share, the text, engagement counts and the post URL as `source`. Note whether the post is from before they joined their current company, since that says less about their current work. For a post about their personal life, record only a one-line summary such as "personal post about a golf weekend", without names of family or friends.
- `appearances`: podcasts, talks, interviews and articles

## Leave out

The profile includes date of birth, photos, "people also viewed", volunteering and other personal details. Don't record them: the audit is about people's professional roles, and this goes in front of the client. Don't record emails or phone numbers either.

## Notes

- Match each result to the right person using the LinkedIn slug. If a profile came back empty or failed, say so rather than searching for someone with the same name.
- Clay refreshes profiles periodically. Record `last_refresh` in `notes` if it's more than 6 months old.

Write `02-extract/people.json` in the audit folder.
