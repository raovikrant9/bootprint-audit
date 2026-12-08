"""Map a company's current employees from Clay's people search, for the org map.

Usage:
  python3 -B scripts/clay_org.py <audit_folder>

Reads the domain and company LinkedIn URL from <audit_folder>/01-inputs.json. Runs one people search per
seniority level (Clay's own labels), so each person comes back tagged with a level, and writes:
  - 02-extract/raw/clay/org-people.json: the raw records, by seniority
  - 02-extract/org-people.json: the same people in the shared fact format, one fact per person

Searches use Clay's daily search quota, not data credits, so there's no credit plan. Results are cached:
if org-people.json exists in raw, the searches aren't run again (pass --refresh to rerun them).

Clay's people data lags LinkedIn and misses people, so the list is a floor, and it has no reporting lines.
"""

import argparse
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from clay_company import ROOT, ClayError, clay, company_filter, search  # noqa: E402

# Local-language country names and metro areas Clay sometimes returns as the last part of a location.
COUNTRY_ALIASES = {
    "españa": "Spain", "nederland": "Netherlands", "deutschland": "Germany", "brasil": "Brazil", "italia": "Italy",
    "méxico": "Mexico", "suisse": "Switzerland", "schweiz": "Switzerland", "österreich": "Austria", "belgië": "Belgium",
    "belgique": "Belgium", "polska": "Poland", "türkiye": "Turkey", "中国": "China", "日本": "Japan", "대한민국": "South Korea",
    "amsterdam area": "Netherlands", "greater valencia metropolitan area": "Spain", "greater madrid metropolitan area": "Spain",
    "greater barcelona metropolitan area": "Spain", "greater paris metropolitan region": "France", "greater london": "United Kingdom",
    "london area, united kingdom": "United Kingdom", "greater sydney area": "Australia", "greater singapore": "Singapore",
}


def country_of(location):
    if not location:
        return "unknown"
    last = location.split(",")[-1].strip()
    for alias, country in COUNTRY_ALIASES.items():
        if last.lower() == alias or last.lower().startswith(alias) or alias in location.lower() and len(alias) > 6:
            return country
    if any("\u4e00" <= ch <= "\u9fff" for ch in last):
        return "China"
    return last


SENIORITIES = ["Founder", "Owner", "Board Member", "Partner", "C-suite", "VP", "Director", "Head", "Manager",
               "Senior", "Mid-level", "Entry", "Intern / In Training", "Unknown"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("audit_folder")
    parser.add_argument("--refresh", action="store_true", help="rerun the searches even if cached")
    args = parser.parse_args()

    config = json.loads((ROOT / "config" / "clay.json").read_text())
    folder = Path(args.audit_folder)
    inputs = json.loads((folder / "01-inputs.json").read_text())
    domain = inputs["company_domain"].lower().removeprefix("www.")
    linkedin = inputs.get("company_linkedin_url") or ""
    raw = folder / "02-extract" / "raw" / "clay"
    raw.mkdir(parents=True, exist_ok=True)
    raw_path = raw / "org-people.json"

    if raw_path.exists() and not args.refresh:
        print("SKIP  org searches cached (pass --refresh to rerun)")
        org = json.loads(raw_path.read_text())
    else:
        try:
            clay("whoami")
        except ClayError as error:
            print(f"ERROR not signed in to Clay ({error}). Run: clay login")
            sys.exit(1)
        ids = company_filter(domain, linkedin)
        cap = config.get("org_max_per_seniority", 300)
        org = {}
        for level in SENIORITIES:
            query = (f"select from people where clay.filter_to_companies(({ids})) "
                     f"and experiences.any(is_current = true and seniority = {json.dumps(level)})")
            try:
                records, more = search(query, config["people_page_size"], cap)
                org[level] = {"count": len(records), "partial": more, "people": records}
                print(f"OK    org/{level}: {len(records)}{'+ (capped)' if more else ''}")
            except ClayError as error:
                org[level] = {"error": str(error)}
                print(f"ERROR org/{level}: {error}")
        raw_path.write_text(json.dumps(org, indent=2, ensure_ascii=False))

    write_facts(folder, org, domain)


def write_facts(folder, org, domain):
    today = date.today()
    facts, by_url, by_name_title, notes, dupes, board = [], {}, {}, [], [], []
    for level, group in org.items():
        if "error" in group:
            notes.append(f"Search for seniority '{level}' failed: {group['error']}")
            continue
        if group.get("partial"):
            notes.append(f"Seniority '{level}' hit the per-level cap, so it's incomplete.")
        for person in group["people"]:
            url = person.get("linkedin_url") or ""
            role = next(iter(person.get("matched_experiences") or []), {})
            loc = person.get("location") or {}
            loc_name = loc.get("name") or role.get("location") or ""
            name, title = person.get("name") or "?", role.get("title") or "?"
            if url and url in by_url:
                facts[by_url[url]]["note"] += f"; also listed under seniority {level}"
                continue
            key = (name.lower(), title.lower())
            if key in by_name_title:
                dupes.append(f"{name} ({title})")
                facts[by_name_title[key]]["note"] += f"; duplicate profile {url} dropped"
                continue
            fact = {"category": level, "field": name,
                    "value": f"{title} · since {role.get('start_date') or '?'} · {loc_name}",
                    "source": f"clay:search {url}", "source_type": "provider", "retrieved": today.isoformat(),
                    "note": f"Clay seniority label: {level}",
                    "_country": country_of(loc_name),
                    "_start": role.get("start_date") or ""}
            if level == "Board Member":
                fact["note"] += "; board member, probably not staff"
                board.append(name)
            by_url[url] = by_name_title[key] = len(facts)
            facts.append(fact)

    cutoff = f"{today.year - 1}-{today.month:02d}"
    staff = [f for f in facts if f["category"] != "Board Member"]
    by_level = {}
    by_country = {}
    by_start = {}
    for f in staff:
        by_level[f["category"]] = by_level.get(f["category"], 0) + 1
        by_country[f["_country"]] = by_country.get(f["_country"], 0) + 1
        if f["_start"] >= cutoff:
            by_start[f["_start"][:7]] = by_start.get(f["_start"][:7], 0) + 1
    for f in facts:
        f.pop("_country"); f.pop("_start")
    sort = lambda d: dict(sorted(d.items(), key=lambda kv: -kv[1]))  # noqa: E731
    base = {"source": "clay:search", "source_type": "provider", "retrieved": today.isoformat()}
    summary = [
        {"category": "summary", "field": "people found", **base,
         "value": f"{len(staff)} staff after removing {len(dupes)} duplicate profile(s) and {len(board)} board member(s)",
         "note": "A floor, not a headcount. Duplicates: " + (", ".join(dupes) or "none") + ". Board: " + (", ".join(board) or "none")},
        {"category": "summary", "field": "staff by seniority", "value": json.dumps(sort(by_level)), **base, "note": "Clay's labels"},
        {"category": "summary", "field": "staff by country", "value": json.dumps(sort(by_country)), **base, "note": "from each person's own location"},
        {"category": "summary", "field": f"role start dates since {cutoff}", "value": json.dumps(dict(sorted(by_start.items()))), **base,
         "note": f"{sum(by_start.values())} people started their current role in the last 12 months; may include internal moves and re-titles"},
    ]
    notes += ["Clay's people data lags LinkedIn and misses people; treat counts as a floor.",
              "Clay has no reporting lines; anything about who reports to whom must be inferred and labelled so.",
              "Seniority is Clay's own label from the title and can be wrong, e.g. 'Head' used for small teams.",
              "Start dates may be internal moves rather than joining dates.",
              "Some matches can be stale or wrong (a past intern still listed, someone at a similarly named company); processors should exclude obvious ones and say which."]
    out = {"extractor": "scripts/clay_org.py", "status": "partial" if any("failed" in n for n in notes) else "complete",
           "notes": notes, "facts": summary + facts}
    path = folder / "02-extract" / "org-people.json"
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False))
    print(f"WROTE {path} ({len(staff)} staff; {len(dupes)} duplicates and {len(board)} board members set aside)")


if __name__ == "__main__":
    main()
