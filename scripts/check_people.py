"""Check the project team's LinkedIn URLs against Clay before any paid enrichment.

Usage:
  python3 -B scripts/check_people.py <audit_folder>

For each person in 01-inputs.json, searches Clay's people data (free, daily search quota) for current employees
of the company whose name contains the person's first and last name, and compares LinkedIn usernames.
Prints one line per person:
  OK        the URL matches a current employee in Clay
  MISMATCH  Clay holds a different URL for someone with this name at this company (shows it)
  NOT FOUND nobody with this name at this company in Clay (the URL may still be right; Clay misses people)
Writes the results to 02-extract/raw/clay/people-check.json. Spends no credits.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from clay_company import ClayError, clay, company_filter, search  # noqa: E402


def username(url):
    parts = [p for p in (url or "").split("?")[0].split("/") if p]
    return parts[parts.index("in") + 1].lower() if "in" in parts and parts.index("in") + 1 < len(parts) else None


def name_tokens(name):
    words = [w for w in name.replace(",", " ").split() if len(w.rstrip(".")) > 1]
    return (words[0], words[-1]) if len(words) >= 2 else (name, None)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("audit_folder")
    args = parser.parse_args()

    folder = Path(args.audit_folder)
    inputs = json.loads((folder / "01-inputs.json").read_text())
    ids = company_filter(inputs["company_domain"].lower().removeprefix("www."), inputs.get("company_linkedin_url") or "")
    try:
        clay("whoami")
    except ClayError as error:
        print(f"ERROR not signed in to Clay ({error}). Run: clay login")
        sys.exit(1)

    results = []
    for person in inputs.get("people", []):
        first, last = name_tokens(person["name"])
        condition = f"full_name contains {json.dumps(first)}" + (f" and full_name contains {json.dumps(last)}" if last else "")
        query = f"select from people where clay.filter_to_companies(({ids})) and {condition}"
        given = username(person.get("linkedin_url"))
        try:
            records, _ = search(query, 10, 10)
        except ClayError as error:
            print(f"ERROR {person['name']}: {error}")
            results.append({"name": person["name"], "given": person.get("linkedin_url"), "status": "error", "error": str(error)})
            continue
        matches = [{"name": r.get("name"), "linkedin_url": r.get("linkedin_url"),
                    "title": next(iter(r.get("matched_experiences") or []), {}).get("title")} for r in records]
        if any(username(m["linkedin_url"]) == given for m in matches):
            status = "ok"
            print(f"OK        {person['name']}: {person.get('linkedin_url')}")
        elif matches:
            status = "mismatch"
            shown = "; ".join(f"{m['name']} ({m['title']}) {m['linkedin_url']}" for m in matches[:3])
            print(f"MISMATCH  {person['name']}: given {person.get('linkedin_url')}, Clay has {shown}")
        else:
            status = "not_found"
            print(f"NOT FOUND {person['name']}: nobody with this name at this company in Clay")
        results.append({"name": person["name"], "given": person.get("linkedin_url"), "status": status, "clay_matches": matches})

    out = folder / "02-extract" / "raw" / "clay"
    out.mkdir(parents=True, exist_ok=True)
    (out / "people-check.json").write_text(json.dumps(results, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
