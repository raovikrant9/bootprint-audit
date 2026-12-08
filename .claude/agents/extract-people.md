---
name: extract-people
description: Collects LinkedIn profile and career history for each person on the client's project team from Clay (scripts/clay_people.py), their latest LinkedIn posts from RapidAPI (scripts/rapidapi_linkedin.py), plus their public talks, articles and career history from web search. Used by the /audit workflow at the extract stage.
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

   Then get their posts from RapidAPI, also once:

   ```
   python3 -B scripts/rapidapi_linkedin.py <audit folder> --people
   ```

   It works the same way (cache, credit cap, `STOP` means nothing was spent) and costs 1 RapidAPI credit per person. Clay's own posts routine is turned off in `config/clay.json`.

2. **Read the results** in `02-extract/raw/clay/people-enrich-person.json`. Each entry in `data` has an `id` (the LinkedIn slug), a `status`, and the profile under `result["Enrich person"]`.

3. **If Clay's profile failed or came back empty,** fall back to web search for career history: search `"<name>" "<company>"` and `"<name>" <current title>`, and read pages that are clearly about this person (company bios, speaker pages, interviews, conference listings). Record past roles you find with `source_type: "page"`, and say in `notes` that career history comes from web search, not the profile. Never take a role from a page about someone with the same name; check company, title or location.

4. **Public appearances.** For each person, run one WebSearch for `"<name>" podcast OR webinar OR interview OR talk`, and if they've been in their current role for under a year, one for `"<name>"` plus their previous company. Searching the name with a large company's name mostly returns pages about the company. Record podcasts, talks, interviews and articles by them from the last two years, and skip directory and profile-aggregator pages.

5. **Read the posts** in `02-extract/raw/rapidapi/person-posts-<linkedin username>.json`. `data` is a list of the latest posts, each with `text`, `postedDate`, `totalReactionCount`, `commentsCount`, `repostsCount`, `postUrl`, `author.username` and a `reposted` flag. A post whose author isn't the person is a repost of someone else's. Older audits may instead have Clay's `02-extract/raw/clay/people-posts.json`, with posts under `result.result.posts`.

## What to capture

Set `field` to the person's name followed by a label, such as "Alex Pinto: current role".

- `profile`: headline, current title and company, start date in the current role, location, summary, connections and followers
- `career`: one fact per role in `experience`, with company, title, start and end dates, and description where given
- `skills`: skills, certifications, courses and publications, especially anything about GTM tools, CRMs, automation, data or code
- `education`: degree, school and years
- `posts`: one fact per post, with date, whether it's an original post or a repost (and whose), the text, engagement counts and the post URL as `source`. Note whether the post is from before they joined their current company, since that says less about their current work. For a post about their personal life, record only a one-line summary such as "personal post about a golf weekend", without names of family or friends.
- `appearances`: podcasts, talks, interviews and articles

## Leave out

The profile includes date of birth, photos, "people also viewed", volunteering and other personal details. Don't record them: the audit is about people's professional roles, and this goes in front of the client. Don't record emails or phone numbers either.

## Notes

- Match each result to the right person using the LinkedIn slug. If a profile came back empty or failed, say so rather than searching for someone with the same name.
- Clay refreshes profiles periodically. Record `last_refresh` in `notes` if it's more than 6 months old.

Write `02-extract/people.json` in the audit folder.
