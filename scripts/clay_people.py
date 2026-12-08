"""Enrich the client's project team from Clay with the clay CLI, inside a credit budget.

Usage:
  python3 -B scripts/clay_people.py <audit_folder> --plan
  python3 -B scripts/clay_people.py <audit_folder>

Reads the people from <audit_folder>/01-inputs.json and writes raw results to
<audit_folder>/02-extract/raw/clay/. Each enabled routine in `person_routines`
(config/clay.json) runs once for all uncached people.

Guardrails match scripts/clay_company.py: cached people are never re-run, the plan is
refused over `max_credits_people` or at 10% or more of the balance, failed runs aren't
retried, and every run is logged in spend-log.json.

Routines are managed ones found by name, or workspace ones given by `id`. `credits_per_person`
overrides Clay's estimate where real charges are known to differ. Workflow routines log Clay's
metered credits; other routines log the balance change, which can include other people's
spending because the workspace is shared.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from clay_company import ROOT, ClayError, balance, clay, clay_lock, load_json, managed_routines, now, slug  # noqa: E402


def person_key(person):
    return person["linkedin_url"].rstrip("/").split("/")[-1].lower()


def credits_used(routine_id, runs, before, after):
    """Clay's metered credits for workflow routines; otherwise the balance change."""
    if routine_id.startswith("workflow:"):
        workflow = routine_id.split(":", 1)[1]
        try:
            latest = sorted(clay("workflows", "runs", "list", workflow).get("data", []), key=lambda r: r["createdAt"])[-runs:]
            used = sum(clay("workflows", "runs", "get", workflow, r["runId"]).get("dataCreditsUsed") or 0 for r in latest)
            return {"credits_used": round(used, 4), "credits_source": "metered"}
        except (ClayError, KeyError) as error:
            print(f"NOTE  couldn't read metered credits: {error}")
    if isinstance(before, (int, float)) and isinstance(after, (int, float)):
        return {"credits_used": round(before - after, 4), "credits_source": "balance change, may include others"}
    return {}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("audit_folder")
    parser.add_argument("--plan", action="store_true", help="price the run and spend nothing")
    args = parser.parse_args()

    config = json.loads((ROOT / "config" / "clay.json").read_text())
    folder = Path(args.audit_folder)
    people = [p for p in json.loads((folder / "01-inputs.json").read_text()).get("people", []) if p.get("linkedin_url")]
    out = folder / "02-extract" / "raw" / "clay"
    out.mkdir(parents=True, exist_ok=True)
    with clay_lock(out):
        run(config, people, out, args)


def run(config, people, out, args):
    cache = load_json(out / "cache.json", {})

    if not people:
        print("SKIP  no people with LinkedIn URLs in 01-inputs.json")
        return
    try:
        current = balance()
        ids = managed_routines()
    except ClayError as error:
        print(f"ERROR Clay unavailable ({error}). Run: clay login")
        sys.exit(1)

    plan = []
    for routine in config["person_routines"]:
        if not routine["enabled"]:
            continue
        name = routine["name"]
        todo = [p for p in people if cache.get(f"{name}:{person_key(p)}", {}).get("status") != "complete"]
        entry = {"name": name, "id": routine.get("id") or ids.get(name), "people": todo, "inputs": routine["inputs"],
                 "file": routine.get("file") or slug(name)}
        if not todo:
            entry["skip"] = "all cached"
        elif not entry["id"]:
            entry["skip"] = "no managed routine with this name"
        else:
            per_run = routine.get("credits_per_person")
            if per_run is None:
                per_run = (clay("routines", "get", entry["id"]).get("estimatedCreditCost") or {}).get("perRun")
            entry["credits"] = None if per_run is None else round(per_run * len(todo), 4)
        plan.append(entry)

    to_run = [p for p in plan if "skip" not in p]
    for p in plan:
        print(f"PLAN  {p['name']}: {p.get('skip') or str(p['credits']) + ' credits for ' + str(len(p['people'])) + ' people'}")
    if any(p["credits"] is None for p in to_run):
        print("STOP  a routine has no cost estimate, so the spend can't be checked. Nothing was run.")
        sys.exit(2)
    total = round(sum(p["credits"] for p in to_run), 4)
    print(f"PLAN  total estimated: {total} credits; cap {config['max_credits_people']}")
    if total > config["max_credits_people"]:
        print(f"STOP  estimated {total} credits is over max_credits_people. Nothing was run.")
        sys.exit(2)
    if current is not None and total >= 0.1 * current:
        print(f"STOP  estimated {total} credits is 10% or more of the remaining balance. Nothing was run.")
        sys.exit(2)
    if args.plan:
        return

    log_path = out / "spend-log.json"
    log = load_json(log_path, [])
    for entry in to_run:
        before = balance()
        items = [{"id": person_key(p), "inputs": {k: v.format(linkedin=p["linkedin_url"]) for k, v in entry["inputs"].items()}}
                 for p in entry["people"]]
        record = {"time": now(), "routine": entry["name"], "people": [i["id"] for i in items],
                  "estimated_credits": entry["credits"], "balance_before": before}
        results = {}
        try:
            started = clay("routines", "runs", "start", entry["id"], "--input", json.dumps({"items": items}))
            record["run_id"] = started["routineRunId"]
            result = clay("routines", "runs", "get", record["run_id"], "--wait", "180", "--limit", "100")
            results = {item.get("id"): item for item in result.get("data", [])}
            # Merge into the existing file, so a run for one new person keeps everyone else's results.
            path = out / f"people-{entry['file']}.json"
            saved = load_json(path, {"data": []})
            saved["data"] = [i for i in saved.get("data", []) if i.get("id") not in results] + result.get("data", [])
            path.write_text(json.dumps(saved, indent=2))
            record["status"] = result.get("status")
        except ClayError as error:
            record["status"] = "failed"
            record["error"] = str(error)
        record["balance_after"] = balance()
        record.update(credits_used(entry["id"], len(items), before, record["balance_after"]))
        # Every person in a started run is cached, whatever the outcome, so no one is paid for twice.
        for item in items:
            status = results.get(item["id"], {}).get("status") or record["status"]
            cache[f"{entry['name']}:{item['id']}"] = {"status": status, "run_id": record.get("run_id"), "time": record["time"]}
            print(f"{'OK   ' if status == 'complete' else 'ERROR'} {entry['name']} / {item['id']}: {status}")
        (out / "cache.json").write_text(json.dumps(cache, indent=2))
        log.append(record)
        log_path.write_text(json.dumps(log, indent=2))
        print(f"SPENT {entry['name']}: {record.get('credits_used', '?')} credits ({record.get('credits_source', 'unknown')})")


if __name__ == "__main__":
    main()
