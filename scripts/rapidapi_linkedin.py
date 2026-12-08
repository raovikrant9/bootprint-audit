"""Collect LinkedIn company and people data from RapidAPI's Professional Network Data API, inside a credit budget.

Usage:
  python3 -B scripts/rapidapi_linkedin.py <audit_folder> --company [--plan]
  python3 -B scripts/rapidapi_linkedin.py <audit_folder> --people [--plan]

--company: company page details, insights and latest posts, from the company LinkedIn URL in 01-inputs.json.
--people:  latest posts for each person in 01-inputs.json with a LinkedIn URL.
--plan:    price the calls and spend nothing.

Guardrails, matching the Clay scripts:
  - Results are cached in <audit_folder>/02-extract/raw/rapidapi/cache.json; a call that was made is never made again,
    whatever its outcome, so nothing is paid for twice.
  - A plan over max_credits_per_audit in config/rapidapi.json is refused.
  - A plan over the credits left this month (as last seen in a response header) is refused.
  - Every call is logged in spend-log.json with the credits left before and after.

Settings: config/rapidapi.json. Key: RAPIDAPI_KEY in .env.
"""

import argparse
import contextlib
import fcntl
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUOTA_FILE = ROOT / "audits" / ".rapidapi-quota.json"  # account-wide, so kept outside any one audit (gitignored)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_json(path, default):
    return json.loads(path.read_text()) if path.exists() else default


def load_env():
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip())


def linkedin_slug(url, kind):
    """The username in a LinkedIn URL: /company/<slug>/ or /in/<slug>/."""
    parts = [p for p in urllib.parse.urlparse(url.strip()).path.split("/") if p]
    marker = "company" if kind == "company" else "in"
    if marker in parts and parts.index(marker) + 1 < len(parts):
        return parts[parts.index(marker) + 1].lower()
    return None


@contextlib.contextmanager
def lock(folder):
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / ".lock", "w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def call(host, path, params, key):
    url = f"https://{host}{path}?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(url, headers={"x-rapidapi-host": host, "x-rapidapi-key": key})
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            body, headers, code = response.read(), response.headers, response.status
    except urllib.error.HTTPError as error:
        body, headers, code = error.read(), error.headers, error.code
    quota = {k: headers.get(f"x-ratelimit-{k}") for k in ("credits-remaining", "credits-limit", "requests-remaining", "requests-limit")}
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        data = {"raw": body.decode(errors="replace")[:2000]}
    return code, data, quota


def is_empty(data):
    """True when a 200 response carries no real content, e.g. insights with every section blank."""
    payload = data.get("data") if isinstance(data, dict) else None
    if payload in (None, [], {}):
        return True
    if isinstance(payload, dict):
        sections = {k: v for k, v in payload.items() if k != "company"}
        return bool(sections) and all(not v or v == {"latestHeadcountByFunction": {"yearMonthOn": {}}} for v in sections.values())
    return False


def build_plan(config, inputs, mode, cache):
    plan = []
    if mode == "company":
        slug = linkedin_slug(inputs.get("company_linkedin_url") or inputs.get("linkedin_url") or "", "company")
        if not slug:
            print("SKIP  no company LinkedIn URL in 01-inputs.json")
            return plan
        for ep in config["company_endpoints"]:
            if ep["enabled"]:
                plan.append({"key": f"{ep['name']}:{slug}", "file": f"{ep['name']}.json", "endpoint": ep, "username": slug})
    else:
        for person in inputs.get("people", []):
            slug = linkedin_slug(person.get("linkedin_url") or "", "person")
            if not slug:
                continue
            for ep in config["person_endpoints"]:
                if ep["enabled"]:
                    plan.append({"key": f"{ep['name']}:{slug}", "file": f"{ep['name']}-{slug}.json", "endpoint": ep, "username": slug})
    for item in plan:
        if item["key"] in cache:
            item["skip"] = f"cached ({cache[item['key']]['status']})"
    return plan


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("audit_folder")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--company", action="store_true")
    group.add_argument("--people", action="store_true")
    parser.add_argument("--plan", action="store_true", help="price the calls and spend nothing")
    args = parser.parse_args()

    load_env()
    key = os.environ.get("RAPIDAPI_KEY")
    if not key:
        print("ERROR missing RAPIDAPI_KEY in .env (see .env.example)")
        sys.exit(1)

    config = json.loads((ROOT / "config" / "rapidapi.json").read_text())
    folder = Path(args.audit_folder)
    inputs = json.loads((folder / "01-inputs.json").read_text())
    out = folder / "02-extract" / "raw" / "rapidapi"
    with lock(out):
        run(config, inputs, "company" if args.company else "people", out, key, args.plan)


def run(config, inputs, mode, out, key, plan_only):
    cache = load_json(out / "cache.json", {})
    plan = build_plan(config, inputs, mode, cache)
    to_run = [p for p in plan if "skip" not in p]
    for p in plan:
        print(f"PLAN  {p['key']}: {p.get('skip') or str(p['endpoint']['credits']) + ' credit(s)'}")
    total = sum(p["endpoint"]["credits"] for p in to_run)
    quota = load_json(QUOTA_FILE, {})
    left = quota.get("credits-remaining")
    left = int(left) if left is not None else None
    left_note = f"{left} left this month as of {quota.get('seen')}" if left is not None else "credits left unknown until the first call"
    print(f"PLAN  total estimated: {total} credits; cap {config['max_credits_per_audit']}; {left_note}")
    if total > config["max_credits_per_audit"]:
        print("STOP  estimate is over max_credits_per_audit. Nothing was run.")
        sys.exit(2)
    if left is not None and total > int(left):
        print("STOP  estimate is more than the credits left this month. Nothing was run.")
        sys.exit(2)
    if plan_only or not to_run:
        return

    log_path = out / "spend-log.json"
    log = load_json(log_path, [])
    for item in to_run:
        ep = item["endpoint"]
        record = {"time": now(), "call": item["key"], "estimated_credits": ep["credits"], "credits_left_before": left}
        try:
            code, data, seen = call(config["host"], ep["path"], {"username": item["username"], **ep["params"]}, key)
        except (urllib.error.URLError, TimeoutError) as error:
            code, data, seen = None, {"error": str(error)}, {}
        if code == 200 and isinstance(data, dict) and data.get("success") is not False:
            status = "empty" if is_empty(data) else "complete"
        else:
            status = "failed"
            record["error"] = (data.get("message") if isinstance(data, dict) else None) or f"HTTP {code}"
        (out / item["file"]).write_text(json.dumps(data, indent=2, ensure_ascii=False))
        if seen.get("credits-remaining") is not None:
            left = int(seen["credits-remaining"])
            QUOTA_FILE.parent.mkdir(parents=True, exist_ok=True)
            QUOTA_FILE.write_text(json.dumps({**seen, "seen": now()}, indent=2))
        record.update({"status": status, "http": code, "credits_left_after": left})
        if isinstance(record["credits_left_before"], int) and isinstance(left, int):
            record["credits_used"] = record["credits_left_before"] - left
        cache[item["key"]] = {"status": status, "time": record["time"]}
        (out / "cache.json").write_text(json.dumps(cache, indent=2))
        log.append(record)
        log_path.write_text(json.dumps(log, indent=2))
        tag = {"complete": "OK   ", "empty": "EMPTY", "failed": "ERROR"}[status]
        print(f"{tag} {item['key']}: {status} (used {record.get('credits_used', '?')} credits; {left} left){' ' + record['error'] if 'error' in record else ''}")


if __name__ == "__main__":
    main()
