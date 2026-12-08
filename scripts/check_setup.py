"""Check that everything the audit workflow needs is installed, signed in and funded. Spends nothing.

Usage:
  python3 -B scripts/check_setup.py

Prints one line per tool, then a summary:
  OK    ready
  WARN  works, but something limits the audit (low balance, account paused, quota unknown)
  MISS  not set up; the line says how to fix it
Exit code 0 when every required tool is OK or WARN, 1 otherwise.

Required: Python 3.9+, Clay CLI (signed in), DataForSEO credentials, RapidAPI key.
Optional, checked by the /audit skill rather than here: Google Drive or Claude Docs connector for publishing.
"""

import base64
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
results = []


def report(status, tool, message):
    results.append(status)
    print(f"{status:<5} {tool}: {message}")


def load_env():
    env = ROOT / ".env"
    if not env.exists():
        return False
    for line in env.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            if value.strip():
                os.environ.setdefault(key.strip(), value.strip())
    return True


def check_python():
    if sys.version_info >= (3, 9):
        report("OK", "Python", f"{sys.version.split()[0]}")
    else:
        report("MISS", "Python", f"{sys.version.split()[0]} is too old; install Python 3.9 or later")


def check_env():
    if load_env():
        report("OK", ".env", "found")
    else:
        report("MISS", ".env", "not found. Run: cp .env.example .env, then fill in the keys below")


def check_clay():
    clay = shutil.which("clay") or str(Path.home() / ".local/bin/clay")
    if not Path(clay).exists():
        report("MISS", "Clay CLI", "not installed. Install it (see https://docs.clay.com, or the clay:setup skill), then run: clay login")
        return
    def run(*args):
        out = subprocess.run([clay, *args], capture_output=True, text=True, timeout=60)
        return json.loads(out.stdout) if out.returncode == 0 else None
    who = run("whoami")
    if not who:
        report("MISS", "Clay CLI", "installed but not signed in. Run: clay login")
        return
    bal = run("credits", "balance") or {}
    workspace = (bal.get("workspace") or who.get("workspace") or {}).get("name", "?")
    credits, actions = bal.get("balance"), bal.get("actionExecutionBalance")
    detail = f"workspace '{workspace}', {credits} data credits, {actions} action executions"
    if actions == 0:
        report("WARN", "Clay", detail + ". Paid routines (company enrichment, tech stack, jobs, person profiles) need action "
               "executions and will be refused until they reset or are topped up. Free people searches still work.")
    elif isinstance(credits, (int, float)) and credits < 200:
        report("WARN", "Clay", detail + ". Data credits are low; an audit uses about 20 for the company and 5 per person.")
    else:
        report("OK", "Clay", detail)


def check_dataforseo():
    login, password = os.environ.get("DATAFORSEO_LOGIN"), os.environ.get("DATAFORSEO_PASSWORD")
    if not login or not password:
        report("MISS", "DataForSEO", "DATAFORSEO_LOGIN and DATAFORSEO_PASSWORD not in .env. Get them at "
               "https://app.dataforseo.com/api-access (the API password, not your account password)")
        return
    auth = base64.b64encode(f"{login}:{password}".encode()).decode()
    request = urllib.request.Request("https://api.dataforseo.com/v3/appendix/user_data", headers={"Authorization": f"Basic {auth}"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.loads(response.read())
    except urllib.error.HTTPError as error:
        report("MISS", "DataForSEO", f"credentials rejected (HTTP {error.code}); check them at https://app.dataforseo.com/api-access")
        return
    except (urllib.error.URLError, TimeoutError) as error:
        report("WARN", "DataForSEO", f"couldn't reach the API ({error})")
        return
    if data.get("status_code") != 20000:
        report("WARN", "DataForSEO", f"{data.get('status_code')} {data.get('status_message')}. If the account is paused, "
               "email support@dataforseo.com")
        return
    result = ((data.get("tasks") or [{}])[0].get("result") or [{}])[0]
    money = result.get("money") or {}
    balance = money.get("balance")
    if isinstance(balance, (int, float)) and balance < 1:
        report("WARN", "DataForSEO", f"balance ${balance:.2f}; an audit costs about $0.21 per market. Top up at https://app.dataforseo.com")
    else:
        report("OK", "DataForSEO", f"balance ${balance}" if balance is not None else "credentials accepted")


def check_rapidapi():
    if not os.environ.get("RAPIDAPI_KEY"):
        report("MISS", "RapidAPI", "RAPIDAPI_KEY not in .env. Sign up at https://rapidapi.com, subscribe to 'Professional Network Data' "
               "(https://rapidapi.com/rockapis-rockapis-default/api/professional-network-data, free Basic plan), "
               "then copy your key from https://rapidapi.com/developer/apps")
        return
    quota_file = ROOT / "audits" / ".rapidapi-quota.json"
    if quota_file.exists():
        quota = json.loads(quota_file.read_text())
        left = quota.get("credits-remaining")
        status = "WARN" if left is not None and int(left) < 8 else "OK"
        report(status, "RapidAPI", f"key set; {left} of {quota.get('credits-limit')} credits left this month as of {quota.get('seen', '?')[:10]}"
               + ("; an audit uses about 8" if status == "WARN" else ""))
    else:
        report("OK", "RapidAPI", "key set; credits left will show after the first call (an audit uses about 8)")


def main():
    print("Checking the audit setup. Nothing here spends credits.\n")
    check_python()
    check_env()
    check_clay()
    check_dataforseo()
    check_rapidapi()
    missing = results.count("MISS")
    warned = results.count("WARN")
    print()
    if missing:
        print(f"NOT READY  {missing} tool(s) to set up. Fix the MISS lines above, then run this again.")
        sys.exit(1)
    print(f"READY  {'with ' + str(warned) + ' warning(s): the audit will run, but some data may be missing' if warned else 'everything is set up'}")


if __name__ == "__main__":
    main()
