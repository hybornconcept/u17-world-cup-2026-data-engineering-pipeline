import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

LEAGUE_SLUG = "fifa.world.u17"
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
CLEAN_DIR = DATA_DIR / "clean"
DB_PATH = DATA_DIR / "u17.duckdb"
RAW_ESPN_DIR = RAW_DIR / "espn"
RAW_WIKI_DIR = RAW_DIR / "wikipedia"

MONTHS = ("202611", "202612")
TOURNAMENT_START = "2026-11-19"
TOURNAMENT_END = "2026-12-13"
# ESPN ends a match with one of these. FINAL_PEN = decided on penalties (3 of the first 96 matches).
FINAL_STATUSES = ("STATUS_FULL_TIME", "STATUS_FINAL_PEN", "STATUS_FINAL_AET")

ESPN_BASE_URL = "https://site.api.espn.com/apis/site/v2/sports/soccer"
WIKI_SQUADS_URL = "https://en.wikipedia.org/wiki/2026_FIFA_U-17_World_Cup_squads"
ESPN_LIMIT = 1000
REQUEST_TIMEOUT = 30
RETRY_TOTAL = 3
SLEEP_SECONDS = 1

BIGQUERY_PROJECT_ID = os.getenv("BIGQUERY_PROJECT_ID", "").strip()
BIGQUERY_DATASET = os.getenv("BIGQUERY_DATASET", "u17_world_cup_2026").strip()

_creds = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
if _creds and not _creds.startswith("{") and not Path(_creds).is_absolute():
    GOOGLE_APPLICATION_CREDENTIALS = str(BASE_DIR / _creds)
else:
    GOOGLE_APPLICATION_CREDENTIALS = _creds
