import json
import time
import requests
from .config import MONTHS, RAW_ESPN_DIR, RAW_WIKI_DIR, SLEEP_SECONDS
from .fetch import get_session, get_scoreboard, get_summary, get_wikipedia

def ingest():
    RAW_ESPN_DIR.mkdir(parents=True, exist_ok=True)
    RAW_WIKI_DIR.mkdir(parents=True, exist_ok=True)
    s = get_session()
    for m in MONTHS:
        cache_file = RAW_ESPN_DIR / f"scoreboard_{m}.json"
        try:
            data = get_scoreboard(s, m)
            cache_file.write_text(json.dumps(data), encoding="utf-8")
        except requests.exceptions.RequestException as e:
            if cache_file.exists():
                print(f"WARN: scoreboard {m} fetch failed, using cached file: {e}")
                data = json.loads(cache_file.read_text(encoding="utf-8"))
            else:
                print(f"FAIL: scoreboard {m} fetch failed and no cache exists")
                raise
        time.sleep(SLEEP_SECONDS)
    for m in MONTHS:
        data = json.loads((RAW_ESPN_DIR / f"scoreboard_{m}.json").read_text(encoding="utf-8"))
        for ev in data.get("events", []):
            assert "competitions" in ev, "event missing competitions"
            status = ev.get("status", {}).get("type", {}).get("name", "")
            if status != "STATUS_FULL_TIME":
                continue
            f = RAW_ESPN_DIR / f"summary_{ev['id']}.json"
            if f.exists():
                continue
            try:
                f.write_text(json.dumps(get_summary(s, ev["id"])), encoding="utf-8")
            except requests.exceptions.RequestException as e:
                print(f"WARN: summary {ev['id']} fetch failed, skipping: {e}")
                continue
            time.sleep(SLEEP_SECONDS)
    wiki_file = RAW_WIKI_DIR / "squads.html"
    if not wiki_file.exists():
        try:
            wiki_file.write_text(get_wikipedia(s), encoding="utf-8")
        except requests.exceptions.RequestException as e:
            print(f"WARN: wikipedia fetch failed: {e}")
            raise
        time.sleep(SLEEP_SECONDS)