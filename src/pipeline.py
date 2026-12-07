import sys
from .config import BIGQUERY_PROJECT_ID, GOOGLE_APPLICATION_CREDENTIALS
from .ingest import ingest
from .transform import transform

MINIMUM_ROWS = {"nations": 48, "matches": 100, "players": 1000, "events": 1000}


def main():
    ingest()
    counts = transform()  # raises if a critical data-quality check fails
    print(f"Counts: {counts}")
    short = {t: (counts.get(t, 0), need) for t, need in MINIMUM_ROWS.items() if counts.get(t, 0) < need}
    if short:
        print(f"FAIL below minimum rows (got, need): {short}")
        sys.exit(1)
    if BIGQUERY_PROJECT_ID and GOOGLE_APPLICATION_CREDENTIALS:
        from .load_bigquery import load_all
        load_all()
    else:
        print("BigQuery skipped, no credentials set")
    print("ETL DONE")


if __name__ == "__main__":
    main()
