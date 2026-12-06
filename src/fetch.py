import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry
from .config import LEAGUE_SLUG, ESPN_BASE_URL, WIKI_SQUADS_URL, ESPN_LIMIT, REQUEST_TIMEOUT, RETRY_TOTAL

BASE = f"{ESPN_BASE_URL}/{LEAGUE_SLUG}"

def get_session():
    s = requests.Session()
    s.headers["User-Agent"] = "Mozilla/5.0"
    retry = Retry(total=RETRY_TOTAL, backoff_factor=2, status_forcelist=(429, 500, 502, 503))
    s.mount("https://", HTTPAdapter(max_retries=retry))
    return s

def get_scoreboard(session, month):
    r = session.get(f"{BASE}/scoreboard?dates={month}&limit={ESPN_LIMIT}", timeout=REQUEST_TIMEOUT)
    r.raise_for_status()
    data = r.json()
    assert "events" in data, "scoreboard schema changed"
    return data

def get_summary(session, event_id):
    r = session.get(f"{BASE}/summary?event={event_id}", timeout=REQUEST_TIMEOUT)
    r.raise_for_status()
    return r.json()

def get_wikipedia(session):
    r = session.get(WIKI_SQUADS_URL, timeout=REQUEST_TIMEOUT)
    r.raise_for_status()
    return r.text