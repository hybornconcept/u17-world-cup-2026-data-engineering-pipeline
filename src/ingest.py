import json
import time
import requests
from .config import MONTHS, RAW_ESPN_DIR, RAW_WIKI_DIR, SLEEP_SECONDS, FINAL_STATUSES
from .fetch import get_session, get_scoreboard, get_summary, get_wikipedia


def _summary_complete(path):
    """A cached summary is only reusable if it has lineups. Summaries cached before kick-off are empty shells."""
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    rosters = d.get("rosters") or []
    return bool(rosters) and all("roster" in r for r in rosters)


def ingest():
    RAW_ESPN_DIR.mkdir(parents=True, exist_ok=True)
    RAW_WIKI_DIR.mkdir(parents=True, exist_ok=True)
    s = get_session()
    for m in MONTHS:
        cache_file = RAW_ESPN_DIR / f"scoreboard_{m}.json"
        try:
            cache_file.write_text(json.dumps(get_scoreboard(s, m)), encoding="utf-8")
        except requests.exceptions.RequestException as e:
            if not cache_file.exists():
                raise
            print(f"WARN: scoreboard {m} failed, using cached file: {e}")
        time.sleep(SLEEP_SECONDS)
    for m in MONTHS:
        data = json.loads((RAW_ESPN_DIR / f"scoreboard_{m}.json").read_text(encoding="utf-8"))
        for ev in data.get("events", []):
            if ev.get("status", {}).get("type", {}).get("name") not in FINAL_STATUSES:
                continue
            f = RAW_ESPN_DIR / f"summary_{ev['id']}.json"
            if f.exists() and _summary_complete(f):
                continue
            try:
                f.write_text(json.dumps(get_summary(s, ev["id"])), encoding="utf-8")
            except requests.exceptions.RequestException as e:
                print(f"WARN: summary {ev['id']} failed, will retry next run: {e}")
                continue
            time.sleep(SLEEP_SECONDS)
    wiki_file = RAW_WIKI_DIR / "squads.html"
    if not wiki_file.exists():
        wiki_file.write_text(get_wikipedia(s), encoding="utf-8")
