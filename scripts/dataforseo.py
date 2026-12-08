"""Fetch search traffic and SEO data for a domain from DataForSEO.

Usage: python3 scripts/dataforseo.py <domain> <output_dir> [--brand WORD ...] [--location-code 2840] [--language-code en]

--brand words (repeatable) are excluded from the non-brand keyword list, e.g. --brand acme.
Without them, the first part of the domain is used.

API keys come from DATAFORSEO_LOGIN and DATAFORSEO_PASSWORD in .env or the environment.
Settings come from config/dataforseo.json; the flags override its market.
Saves one raw JSON file per endpoint to output_dir and prints a status line for each.
API docs: https://docs.dataforseo.com/v3/
"""

import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

API = "https://api.dataforseo.com/v3/"
ROOT = Path(__file__).resolve().parent.parent
EARLIEST_HISTORY = date(2020, 10, 1)  # earliest date_from the historical endpoint accepts


def load_env():
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def months_ago(months):
    today = date.today()
    total = today.year * 12 + today.month - 1 - months
    return max(date(total // 12, total % 12 + 1, 1), EARLIEST_HISTORY)


def call(endpoint, payload, auth):
    request = urllib.request.Request(
        API + endpoint,
        data=json.dumps([payload]).encode(),
        headers={"Authorization": "Basic " + auth, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        return {"status_code": error.code, "status_message": error.read().decode(errors="replace")}
    except urllib.error.URLError as error:
        return {"status_code": None, "status_message": str(error.reason)}


def status(result):
    """Return (ok, message) from the task-level status, which DataForSEO reports separately."""
    tasks = result.get("tasks") or []
    if tasks:
        task = tasks[0]
        return task.get("status_code") == 20000, f"{task.get('status_code')} {task.get('status_message')}"
    return False, f"{result.get('status_code')} {result.get('status_message')}"


def main():
    config = json.loads((ROOT / "config" / "dataforseo.json").read_text())

    parser = argparse.ArgumentParser()
    parser.add_argument("domain")
    parser.add_argument("output_dir")
    parser.add_argument("--location-code", type=int, default=config["location_code"])
    parser.add_argument("--language-code", default=config["language_code"])
    parser.add_argument("--brand", action="append", default=[], help="brand word to exclude from non-brand keywords")
    args = parser.parse_args()

    load_env()
    login = os.environ.get("DATAFORSEO_LOGIN")
    password = os.environ.get("DATAFORSEO_PASSWORD")
    if not login or not password:
        print("ERROR missing credentials: add DATAFORSEO_LOGIN and DATAFORSEO_PASSWORD to .env")
        sys.exit(1)
    auth = base64.b64encode(f"{login}:{password}".encode()).decode()

    # DataForSEO expects a bare domain: no protocol, no www.
    domain = args.domain.lower().removeprefix("https://").removeprefix("http://").removeprefix("www.").split("/")[0]
    market = {"location_code": args.location_code, "language_code": args.language_code}

    brand_words = [word.lower() for word in args.brand] or [domain.split(".")[0]]
    brand_filters = []
    for word in brand_words[:8]:  # the API allows up to 8 filters
        if brand_filters:
            brand_filters.append("and")
        brand_filters.append(["keyword_data.keyword", "not_like", f"%{word}%"])

    endpoints = {
        "rank_overview": ("dataforseo_labs/google/domain_rank_overview/live", {"target": domain, **market}),
        "historical": (
            "dataforseo_labs/google/historical_rank_overview/live",
            {"target": domain, **market, "date_from": months_ago(config["history_months"]).isoformat()},
        ),
        "ranked_keywords": (
            "dataforseo_labs/google/ranked_keywords/live",
            {
                "target": domain,
                **market,
                "item_types": config["keyword_types"],
                "limit": config["top_keywords"],
                "order_by": ["ranked_serp_element.serp_item.etv,desc"],
            },
        ),
        "nonbrand_keywords": (
            "dataforseo_labs/google/ranked_keywords/live",
            {
                "target": domain,
                **market,
                "item_types": config["keyword_types"],
                "limit": config["top_nonbrand_keywords"],
                "order_by": ["ranked_serp_element.serp_item.etv,desc"],
                "filters": brand_filters,
            },
        ),
        "competitors": (
            "dataforseo_labs/google/competitors_domain/live",
            {
                "target": domain,
                **market,
                "limit": config["competitors"],
                "exclude_top_domains": True,
                "exclude_domains": [domain] + config["competitor_exclude_domains"],
            },
        ),
        "backlinks": ("backlinks/summary/live", {"target": domain}),
    }

    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    for name, (endpoint, payload) in endpoints.items():
        if not config["endpoints"].get(name, True):
            print(f"SKIP  {name}: turned off in config/dataforseo.json")
            continue
        result = call(endpoint, payload, auth)
        (out / f"{name}.json").write_text(json.dumps(result, indent=2))
        ok, message = status(result)
        print(f"{'OK   ' if ok else 'ERROR'} {name}: {message}")


if __name__ == "__main__":
    main()
