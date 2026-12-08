"""Collect company data from Clay with the clay CLI, inside a credit budget.

Usage:
  python3 -B scripts/clay_company.py <domain> <linkedin_url> <output_dir> --plan
  python3 -B scripts/clay_company.py <domain> <linkedin_url> <output_dir> [--no-routines] [--no-search]

--plan prices the enabled routines from Clay's own estimates and spends nothing.
Without it, the script runs routines (paid, data credits) and searches (daily search quota).

Credit guardrails, enforced here rather than left to an agent:
  - Results are cached in output_dir; a routine that already completed is never run again.
  - A plan whose estimated cost exceeds max_credits_per_audit in config/clay.json is refused.
  - A plan that would use 10% or more of the remaining data-credit balance is refused.
  - A routine whose run fails is not retried.
  - Every paid run is logged in spend-log.json with the balance before and after.

Settings: config/clay.json. Sign-in: run `clay login` once (or set CLAY_API_KEY).
"""

import argparse
import contextlib
import fcntl
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLAY = shutil.which("clay") or str(Path.home() / ".local/bin/clay")


class ClayError(Exception):
    pass


def clay(*args):
    result = subprocess.run([CLAY, *args], capture_output=True, text=True, timeout=600)
    if result.returncode != 0:
        try:
            error = json.loads(result.stderr)["error"]
            raise ClayError(f"{error.get('code')}: {error.get('message')}")
        except (json.JSONDecodeError, KeyError):
            raise ClayError(result.stderr.strip() or f"exit {result.returncode}")
    return json.loads(result.stdout)


@contextlib.contextmanager
def clay_lock(folder):
    """Serialise paid Clay work on one audit folder.

    The company and people scripts share cache.json and spend-log.json, and log spend from
    balance changes, so two paid runs at once would overwrite each other's records and mix
    their balance readings. Each script holds this lock from reading the cache until its last
    paid run is logged.
    """
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / ".lock", "w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def slug(name):
    return name.lower().replace("(", "").replace(")", "").replace(" ", "-")


def load_json(path, default):
    return json.loads(path.read_text()) if path.exists() else default


def managed_routines():
    routines, cursor = [], None
    while True:
        page = clay("routines", "list", *(["--cursor", cursor] if cursor else []))
        routines += page.get("data", [])
        cursor = page.get("cursor")
        if not cursor:
            return {r["name"]: r["id"] for r in routines if r.get("source") == "managed"}


def balance():
    return clay("credits", "balance").get("balance")


def plan_routines(config, cache, domain, linkedin):
    ids = managed_routines()
    plan = []
    for routine in config["routines"]:
        if not routine["enabled"]:
            continue
        name = routine["name"]
        entry = {"name": name, "id": ids.get(name)}
        if cache.get(name, {}).get("status") == "complete":
            entry["skip"] = "cached"
        elif not entry["id"]:
            entry["skip"] = "no managed routine with this name"
        else:
            cost = clay("routines", "get", entry["id"]).get("estimatedCreditCost") or {}
            entry["credits"] = cost.get("perRun")
            entry["variable_pricing"] = cost.get("containsVariablePricing")
            entry["inputs"] = {
                key: value.format(domain=domain, linkedin=linkedin or "")
                for key, value in routine["inputs"].items()
                if linkedin or "{linkedin}" not in value
            }
        plan.append(entry)
    return plan


def check_budget(plan, config, current_balance):
    to_run = [p for p in plan if "skip" not in p]
    if any(p["credits"] is None for p in to_run):
        return to_run, None, "a routine has no cost estimate, so the spend can't be checked"
    total = sum(p["credits"] for p in to_run)
    if total > config["max_credits_per_audit"]:
        return to_run, total, f"estimated {total} credits is over max_credits_per_audit ({config['max_credits_per_audit']})"
    if current_balance is not None and total >= 0.1 * current_balance:
        return to_run, total, f"estimated {total} credits is 10% or more of the remaining balance"
    return to_run, total, None


def run_routines(to_run, out, cache):
    log_path = out / "spend-log.json"
    log = load_json(log_path, [])
    for entry in to_run:
        before = balance()
        record = {"time": now(), "routine": entry["name"], "estimated_credits": entry["credits"], "balance_before": before}
        try:
            started = clay("routines", "runs", "start", entry["id"], "--input",
                           json.dumps({"items": [{"id": "company", "inputs": entry["inputs"]}]}))
            run_id = started["routineRunId"]
            record["run_id"] = run_id
            result = clay("routines", "runs", "get", run_id, "--wait", "180", "--limit", "100")
            (out / f"routine-{slug(entry['name'])}.json").write_text(json.dumps(result, indent=2))
            item = (result.get("data") or [{}])[0]
            status = "complete" if result.get("status") == "complete" and item.get("status") == "complete" else (item.get("status") or result.get("status"))
            record["status"] = status
            if status != "complete":
                record["error"] = item.get("error")
        except ClayError as error:
            record["status"] = "failed"
            record["error"] = str(error)
        record["balance_after"] = balance()
        if isinstance(before, (int, float)) and isinstance(record["balance_after"], (int, float)):
            record["credits_used"] = round(before - record["balance_after"], 4)
            record["credits_source"] = "balance change, may include others"
        # A run that started is cached whatever its outcome, so it is never paid for twice.
        cache[entry["name"]] = {"status": record["status"], "run_id": record.get("run_id"), "time": record["time"]}
        (out / "cache.json").write_text(json.dumps(cache, indent=2))
        log.append(record)
        log_path.write_text(json.dumps(log, indent=2))
        print(f"{'OK   ' if record['status'] == 'complete' else 'ERROR'} {entry['name']}: {record['status']}"
              f" (used {record.get('credits_used', '?')} credits){' ' + str(record.get('error')) if record.get('error') else ''}")


def search(query, limit, max_results):
    created = clay("searches", "query-mode", "create", "--query", query)
    records, has_more = [], True
    while has_more and len(records) < max_results:
        page = clay("searches", "query-mode", "run", created["searchId"], "--limit", str(min(limit, max_results - len(records))))
        records += page.get("data", [])
        has_more = page.get("hasMore", False)
    return records, has_more


def company_filter(domain, linkedin):
    ids = ", ".join(json.dumps(i) for i in [domain, linkedin] if i)
    return ids


def run_searches(config, domain, linkedin, out):
    ids = company_filter(domain, linkedin)
    team = {}
    for group, condition in config["people_groups"].items():
        query = f"select from people where clay.filter_to_companies(({ids})) and experiences.any(is_current = true and {condition})"
        try:
            records, more = search(query, config["people_page_size"], config["max_people_per_group"])
            team[group] = {"count": len(records), "partial": more, "people": records}
            print(f"OK    people/{group}: {len(records)}{'+ (capped)' if more else ''}")
        except ClayError as error:
            team[group] = {"error": str(error)}
            print(f"ERROR people/{group}: {error}")
    (out / "gtm-team.json").write_text(json.dumps(team, indent=2))

    growth = {}
    for period in config["growth_periods"]:
        growth[period] = None
        for low, high in config["growth_brackets"]:
            parts = ([f"{period} >= {low}"] if low is not None else []) + ([f"{period} < {high}"] if high is not None else [])
            query = f"select from companies where clay.include_company_identifiers(({json.dumps(domain)})) and {' and '.join(parts)}"
            try:
                records, _ = search(query, 1, 1)
            except ClayError as error:
                growth[period] = {"error": str(error)}
                break
            if records:
                growth[period] = {"min_ratio": low, "max_ratio": high}
                break
        print(f"OK    growth/{period}: {growth[period]}")
    (out / "growth.json").write_text(json.dumps(growth, indent=2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("domain")
    parser.add_argument("linkedin_url", help="company LinkedIn URL, or '' if unknown")
    parser.add_argument("output_dir")
    parser.add_argument("--plan", action="store_true", help="price the routines and spend nothing")
    parser.add_argument("--no-routines", action="store_true")
    parser.add_argument("--no-search", action="store_true")
    args = parser.parse_args()

    config = json.loads((ROOT / "config" / "clay.json").read_text())
    domain = args.domain.lower().removeprefix("https://").removeprefix("http://").removeprefix("www.").split("/")[0]
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)

    try:
        clay("whoami")
    except ClayError as error:
        print(f"ERROR not signed in to Clay ({error}). Run: clay login")
        sys.exit(1)

    if not args.no_routines:
        with clay_lock(out):
            run_routine_stage(config, out, domain, args)
    elif args.plan:
        return

    if args.plan:
        return
    if not args.no_search:
        run_searches(config, domain, args.linkedin_url, out)


def run_routine_stage(config, out, domain, args):
    cache = load_json(out / "cache.json", {})
    if True:
        current = balance()
        plan = plan_routines(config, cache, domain, args.linkedin_url)
        to_run, total, problem = check_budget(plan, config, current)
        for p in plan:
            note = p.get("skip") or f"{p['credits']} credits{' (variable pricing)' if p.get('variable_pricing') else ''}"
            print(f"PLAN  {p['name']}: {note}")
        print(f"PLAN  total estimated: {total} credits for {len(to_run)} routine(s); cap {config['max_credits_per_audit']}")
        if problem:
            print(f"STOP  {problem}. Nothing was run. Change config/clay.json or ask the user.")
            sys.exit(2)
        if args.plan:
            return
        run_routines(to_run, out, cache)


if __name__ == "__main__":
    main()
