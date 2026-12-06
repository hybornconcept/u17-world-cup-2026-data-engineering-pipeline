import json
from pathlib import Path
from google.cloud import bigquery
from google.oauth2 import service_account
from .config import BASE_DIR, BIGQUERY_PROJECT_ID, BIGQUERY_DATASET, GOOGLE_APPLICATION_CREDENTIALS

TABLES = ["nations", "players", "matches", "events", "team_match_stats", "player_match_stats"]

def load_all():
    if not GOOGLE_APPLICATION_CREDENTIALS:
        print("BigQuery skipped, no credentials")
        return
    creds_path = Path(GOOGLE_APPLICATION_CREDENTIALS)
    if creds_path.exists():
        creds = service_account.Credentials.from_service_account_file(str(creds_path))
    else:
        info = json.loads(GOOGLE_APPLICATION_CREDENTIALS)
        creds = service_account.Credentials.from_service_account_info(info)
    client = bigquery.Client(project=BIGQUERY_PROJECT_ID, credentials=creds)
    client.create_dataset(f"{BIGQUERY_PROJECT_ID}.{BIGQUERY_DATASET}", exists_ok=True)
    for name in TABLES:
        path = BASE_DIR / "data" / "clean" / f"{name}.parquet"
        if not path.exists():
            continue
        table_id = f"{BIGQUERY_PROJECT_ID}.{BIGQUERY_DATASET}.{name}"
        job_config = bigquery.LoadJobConfig(source_format=bigquery.SourceFormat.PARQUET, write_disposition="WRITE_TRUNCATE", autodetect=True)
        with open(path, "rb") as f:
            job = client.load_table_from_file(f, table_id, job_config=job_config)
            job.result()
        print(f"BigQuery loaded: {name}")