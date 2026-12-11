# FIFA U-17 World Cup 2026 | Data Engineering & Performance Analytics

An end-to-end football analytics project that turns match feeds and squad data into tested analytical tables and an interactive Streamlit scouting dashboard.

![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![DuckDB](https://img.shields.io/badge/Warehouse-DuckDB-FFF000?logo=duckdb&logoColor=black)
![Streamlit](https://img.shields.io/badge/App-Streamlit-FF4B4B?logo=streamlit&logoColor=white)
[![Daily ETL](https://github.com/hybornconcept/u17-world-cup-2026-data-engineering-pipeline/actions/workflows/daily.yml/badge.svg)](https://github.com/hybornconcept/u17-world-cup-2026-data-engineering-pipeline/actions/workflows/daily.yml)

![U-17 World Cup data pipeline flowchart](images/u17_pipeline_flowchart.png)

> **Dashboard:** [Open the Streamlit dashboard](https://YOUR-STREAMLIT-APP-URL.streamlit.app)
>
> **Hosting status:** Not hosted yet. Replace the placeholder URL above after publishing the app.

## Project snapshot

| Metric | Current dataset |
| --- | ---: |
| Fixtures processed | 100 |
| Finished matches | 96 |
| Nations | 48 |
| Players | 1,011 |
| Player-match appearances | 3,016 |
| Match events | 1,512 |
| Analytical output tables | 9 |
| Data-quality checks | 14 |

This project is built to answer two questions reliably: **what happened in the tournament, and how confident can we be in the numbers?**

- Ingests ESPN match data and enriches player records with Wikipedia squad information.
- Produces reusable Parquet datasets and DuckDB tables for reporting and analysis.
- Reconciles scores, goals, events, minutes, standings, keys, and source-data edge cases before publishing results.
- Presents tournament, team, player, and match analysis in a multi-page Streamlit dashboard.
- Refreshes the pipeline daily through GitHub Actions.

## Pipeline architecture

| Stage | What happens | Implementation |
| --- | --- | --- |
| **Extract** | Fetches ESPN scoreboards and finished-match summaries; downloads squad enrichment data. | [`src/ingest.py`](src/ingest.py), [`src/fetch.py`](src/fetch.py) |
| **Cache** | Keeps raw source files locally so completed match summaries can be reused on later runs. | `data/raw/` |
| **Transform** | Parses fixtures, events, lineups, player appearances, team statistics, Elo, and per-90 metrics. | [`src/parse.py`](src/parse.py), [`src/metrics.py`](src/metrics.py) |
| **Validate** | Runs reconciliation and integrity checks; stops the pipeline when a critical check fails. | [`src/quality.py`](src/quality.py), [`src/transform.py`](src/transform.py) |
| **Publish** | Writes clean Parquet files and DuckDB tables, then replaces the BigQuery tables. | `data/clean/`, [`src/load_bigquery.py`](src/load_bigquery.py) |
| **Visualize** | Reads BigQuery tables when configured (otherwise uses committed Parquet) and checks for updates every 15 minutes. | [`app/streamlit_app.py`](app/streamlit_app.py), [`app/views/`](app/views/) |

### Data model

The published tables have explicit analytical grains, making it easier to select the right level of detail and avoid accidental double counting.

| Table | Grain | Example use |
| --- | --- | --- |
| `matches` | One row per fixture | Scores, stage, group, venue, and match status |
| `nations` | One row per nation | Group table, tournament record, per-match rates, and Elo |
| `players` | One row per player | Tournament totals, per-90 rates, age, club, and position group |
| `player_match_stats` | One row per player appearance | Match-level player performance and estimated minutes |
| `team_match_stats` | One row per team per match | Match-level team statistics for and against |
| `events` | One row per match event | Goals, cards, penalties, and substitutions |
| `goal_timing` | One row per scoring-time bucket | Goal timing patterns |
| `elo_history` | One row per nation per Elo update | Rating movement through the tournament |
| `data_quality` | One row per validation check | Check status, severity, and diagnostic detail |

## Dashboard

The dashboard is designed to move from tournament-level context to team and player detail.

| Page | What it helps answer |
| --- | --- |
| **Tournament Overview** | Who is leading the Golden Boot race? When are goals scored? Which nations are rising in Elo? |
| **Team Analysis** | How do teams compare in attack, defence, possession, passing, and other match statistics? |
| **Player Scouting** | How does a player compare with position peers? Which players have similar profiles? |
| **Match Analysis** | What happened in a selected match, and how did the teams and lineups compare? |
| **Data and Methodology** | What do the metrics mean, how are they calculated, and what are the data limitations? |

### Selected tournament findings

Snapshot of the 96 finished matches in the current dataset:

| Finding | Result |
| --- | ---: |
| Goals per match | **3.53** (339 goals) |
| Both teams scored | **46%** (44 of 96 matches) |
| Goals scored from the 76th minute onward | **17%** |
| Goals scored by substitutes | **18%** (59 of 331 non-own goals) |
| In-play penalty conversion | **59%** (27 of 46) |
| More possession and won, same match set | **61%** |

Team sample sizes are small, and player per-90 rates based on limited minutes should be interpreted cautiously.

## Data quality and source handling

The pipeline uses a fail-fast quality gate: any failed **critical** check raises an error and prevents clean outputs from being refreshed. The current snapshot includes 14 checks, covering:

- Final scores are present for finished matches.
- Player goals and own goals reconcile to scoreboard scores across **96 of 96** matches.
- Goal events rebuild the final score across **96 of 96** match timelines.
- The estimated minutes model is exact for **177 of 177** team-matches without a red card.
- Group points and ranks agree with ESPN standings for **48 of 48** nations when the standings source is available.
- Duplicate player, team, or event keys are detected.

Source quirks are handled explicitly rather than silently copied into the dashboard:

| Source issue | Treatment |
| --- | --- |
| A group fixture had an inconsistent upstream group label | Group membership is inferred from each team's other fixtures; the correction is reported as a warning. |
| Attendance is reported as zero for every match | Treated as unavailable and excluded from display. |
| Goalkeeper `shotsFaced` is zero in keeper appearances despite recorded saves | Shots on target against are derived from saves plus goals conceded. |
| Pass and tackle percentages are rounded upstream | Percentages are recomputed from counts. |
| Goal events do not include an assister | Assists are sourced from player-match statistics. |
| Own-goal events identify the beneficiary team | Goal attribution is validated against the final scoreboard. |
| A cached summary was fetched before lineups were available | Ingestion detects incomplete cached summaries and downloads them again. |
| Penalty shootouts use a different final status | Shootout-decided fixtures are included as finished matches. |

Minutes are estimated from substitutions and red-card times. First-half stoppage time is not available in the source, so player minutes may be slightly understated.

## Code examples

### Run the pipeline, tests, and dashboard

```powershell
uv sync --group dev
uv run python -m src.pipeline
uv run pytest -q
uv run streamlit run app/streamlit_app.py
```

### Query the published Parquet data with DuckDB

After running the pipeline, this Python snippet returns the leading tournament scorers. The same tables are also available in `data/u17.duckdb`.

```python
import duckdb

with duckdb.connect(":memory:") as connection:
    top_scorers = connection.execute(
        """
        SELECT
            player_name,
            nation,
            goals,
            assists,
            minutes,
            goals_90
        FROM read_parquet('data/clean/players.parquet')
        WHERE mp > 0
        ORDER BY goals DESC, assists DESC, minutes ASC
        LIMIT 10
        """
    ).df()

print(top_scorers.to_string(index=False))
```

### Equivalent SQL

```sql
SELECT player_name, nation, goals, assists, minutes, goals_90
FROM read_parquet('data/clean/players.parquet')
WHERE mp > 0
ORDER BY goals DESC, assists DESC, minutes ASC
LIMIT 10;
```

## Run it locally

### Prerequisites

- Python **3.12 or newer**
- [`uv`](https://docs.astral.sh/uv/)
- Network access to the configured data sources for a fresh ingestion

### Setup

```powershell
git clone https://github.com/hybornconcept/u17-world-cup-2026-data-engineering-pipeline.git
cd u17-world-cup-2026-data-engineering-pipeline
uv sync --group dev
uv run python -m src.pipeline
```

To run the dashboard after the pipeline has generated the clean data:

```powershell
uv run streamlit run app/streamlit_app.py
```

The pipeline writes nine `.parquet` files to `data/clean/` and creates `data/u17.duckdb`. The raw source cache is stored under `data/raw/`.

### BigQuery configuration

The daily workflow requires the repository secrets `BIGQUERY_PROJECT_ID` and `GOOGLE_APPLICATION_CREDENTIALS`. The latter is the service-account JSON value (not a file path in GitHub Actions). The account needs permission to create/load tables in the configured BigQuery dataset. If either secret is missing, the workflow fails before claiming the BigQuery refresh succeeded.

For local runs, set the same values in `.env`; credentials may be a path to a service-account JSON file or the JSON itself. Never commit credentials.

## Automation and deployment

### Daily refresh

The [GitHub Actions workflow](.github/workflows/daily.yml) runs at **06:00 UTC** and can also be started manually. It:

1. Checks out the repository and restores the raw-data cache.
2. Installs the project and development dependencies.
3. Runs ingestion, transformations, and critical quality checks.
4. Requires BigQuery credentials, loads all clean tables into BigQuery, and runs the pytest suite.
5. Commits updated `data/clean/*.parquet` files when the outputs change; this also updates a connected Streamlit Community Cloud deployment.

### Publish the dashboard

To host on [Streamlit Community Cloud](https://streamlit.io/cloud):

1. Create a new app from this GitHub repository.
2. Set the entry point to `app/streamlit_app.py`.
3. In the app's **Settings → Secrets**, add the BigQuery settings and service-account fields as TOML. For example:

   ```toml
   [bigquery]
   project_id = "your-gcp-project"
   dataset = "u17_world_cup_2026"

   [bigquery.credentials]
   type = "service_account"
   project_id = "your-gcp-project"
   private_key_id = "..."
   private_key = """-----BEGIN PRIVATE KEY-----
   ...
   -----END PRIVATE KEY-----
   """
   client_email = "..."
   client_id = "..."
   auth_uri = "https://accounts.google.com/o/oauth2/auth"
   token_uri = "https://oauth2.googleapis.com/token"
   auth_provider_x509_cert_url = "https://www.googleapis.com/oauth2/v1/certs"
   client_x509_cert_url = "..."
   ```

   Copy the values from the service-account JSON used by GitHub Actions, keep them private, and grant the account read access to the dataset.
4. Keep the app connected to the repository's `main` branch so updated Parquet snapshots also deploy. The running dashboard reads BigQuery and refreshes its data every 15 minutes; no browser refresh is needed. If BigQuery secrets are not configured in the app, it clearly falls back to committed Parquet instead.
5. Replace the dashboard placeholder link at the top of this README with the published app URL.

## Project map

| Path | Purpose |
| --- | --- |
| [`src/pipeline.py`](src/pipeline.py) | Pipeline entry point, minimum-row guards, and optional BigQuery load |
| [`src/ingest.py`](src/ingest.py) | ESPN and Wikipedia ingestion with local raw-data caching |
| [`src/parse.py`](src/parse.py) | Parsing and normalization of source payloads |
| [`src/metrics.py`](src/metrics.py) | Team/player metrics, goal timing, and Elo calculations |
| [`src/quality.py`](src/quality.py) | Reconciliation and integrity checks |
| [`src/transform.py`](src/transform.py) | Builds, validates, and publishes the analytical tables |
| [`app/views/`](app/views/) | Streamlit dashboard page implementations |
| [`tests/`](tests/) | Pipeline, parsing, metric, and data-quality tests |
| [`images/u17_pipeline_flowchart.png`](images/u17_pipeline_flowchart.png) | Pipeline architecture flowchart |
| [`data/clean/`](data/clean/) | Published Parquet datasets consumed by the dashboard |

## Limitations

- The source is event-count data: it does not include expected goals (xG), pass locations, progressive carries, or pressing actions.
- Minutes are estimated from available lineup, substitution, and red-card information.
- Tournament samples are small, particularly for team-level rates and players with limited appearances.
- ESPN is an unofficial source and its feed structure or field coverage may change. Ingestion assertions and quality checks are intended to surface those changes rather than publish misleading results.

## Tech stack

| Area | Tools |
| --- | --- |
| Language and data processing | Python, pandas, NumPy |
| Storage and analytical queries | Parquet, DuckDB |
| Dashboard and visualization | Streamlit, Plotly |
| Testing | pytest |
| Automation | GitHub Actions |
| Optional warehouse destination | Google BigQuery |
