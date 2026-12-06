import sys
from .ingest import ingest
from .transform import transform
from .config import BIGQUERY_PROJECT_ID, GOOGLE_APPLICATION_CREDENTIALS

def main():
    ingest()
    counts = transform()
    print(f"Counts: {counts}")
    checks = {"nations": (48, 48), "matches": (100, 104), "players": (1000, 1008)}
    for table, (minimum, expected) in checks.items():
        n = counts.get(table, 0)
        if n < minimum:
            print(f"FAIL {table}: {n} rows, minimum {minimum}, expected {expected}")
            sys.exit(1)
    if BIGQUERY_PROJECT_ID and GOOGLE_APPLICATION_CREDENTIALS:
        from .load_bigquery import load_all
        load_all()
    else:
        print("BigQuery skipped, no credentials set")
    print("ETL DONE")

if __name__ == "__main__":
    main()