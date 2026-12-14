import json
from pathlib import Path
from google.cloud import bigquery
from google.oauth2 import service_account
from .config import BASE_DIR, BIGQUERY_PROJECT_ID, BIGQUERY_DATASET, GOOGLE_APPLICATION_CREDENTIALS

TABLES = ["nations", "players", "matches", "events", "team_match_stats", "player_match_stats", "goal_timing", "elo_history", "data_quality"]


def _credentials_from_value(value):
    if value.lstrip().startswith("{"):
        return service_account.Credentials.from_service_account_info(json.loads(value))

    creds_path = Path(value)
    if creds_path.exists():
        return service_account.Credentials.from_service_account_file(str(creds_path))
    return service_account.Credentials.from_service_account_info(json.loads(value))


def load_all():
    if not BIGQUERY_PROJECT_ID:
        raise ValueError("BIGQUERY_PROJECT_ID is empty. Set it in .env or as a CI secret.")
    if not GOOGLE_APPLICATION_CREDENTIALS:
        print("BigQuery skipped, no credentials")
        return
    creds = _credentials_from_value(GOOGLE_APPLICATION_CREDENTIALS)
    client = bigquery.Client(project=BIGQUERY_PROJECT_ID, credentials=creds)
    dataset_ref = bigquery.Dataset(f"{BIGQUERY_PROJECT_ID}.{BIGQUERY_DATASET}")
    client.create_dataset(dataset_ref, exists_ok=True)
    for name in TABLES:
        path = BASE_DIR / "data" / "clean" / f"{name}.parquet"
        if not path.exists():
            print(f"Skip {name}, file not found: {path}")
            continue
        table_id = f"{BIGQUERY_PROJECT_ID}.{BIGQUERY_DATASET}.{name}"
        job_config = bigquery.LoadJobConfig(source_format=bigquery.SourceFormat.PARQUET, write_disposition="WRITE_TRUNCATE", autodetect=True)
        with open(path, "rb") as f:
            job = client.load_table_from_file(f, table_id, job_config=job_config)
            job.result()
        print(f"BigQuery loaded: {name}")