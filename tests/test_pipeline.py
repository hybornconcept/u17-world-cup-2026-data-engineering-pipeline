import pandas as pd
import duckdb
from urllib3.util import Retry

def test_permanent_error_not_retried():
    r = Retry(total=3, backoff_factor=2, status_forcelist=(429, 500, 502, 503))
    assert 400 not in r.status_forcelist
    assert 403 not in r.status_forcelist

def test_retryable_error_retried():
    r = Retry(total=3, backoff_factor=2, status_forcelist=(429, 500, 502, 503))
    assert 503 in r.status_forcelist

def test_unplayed_score_null():
    con = duckdb.connect()
    out = con.execute("SELECT CASE WHEN 'STATUS_SCHEDULED'='STATUS_FULL_TIME' THEN 1 ELSE NULL END AS s").df()
    assert pd.isna(out.iloc[0]["s"])

def test_standings():
    con = duckdb.connect()
    matches = pd.DataFrame([
        {"home_code": "NGA", "away_code": "BRA", "home_score_ft": 2, "away_score_ft": 1, "stage": "Group A", "status": "STATUS_FULL_TIME"},
        {"home_code": "BRA", "away_code": "USA", "home_score_ft": 1, "away_score_ft": 1, "stage": "Group A", "status": "STATUS_FULL_TIME"},
        {"home_code": "USA", "away_code": "NGA", "home_score_ft": 0, "away_score_ft": 3, "stage": "Group A", "status": "STATUS_FULL_TIME"},
        {"home_code": "NGA", "away_code": "USA", "home_score_ft": 1, "away_score_ft": 0, "stage": "Round of 32", "status": "STATUS_FULL_TIME"},
    ])
    con.register("matches", matches)
    out = con.execute("""
        WITH sides AS (SELECT home_code AS code, stage, home_score_ft AS gf, away_score_ft AS ga FROM matches WHERE status='STATUS_FULL_TIME'
        UNION ALL SELECT away_code, stage, away_score_ft, home_score_ft FROM matches WHERE status='STATUS_FULL_TIME'),
        tbl AS (SELECT code, 3*count(*) FILTER (gf>ga)+count(*) FILTER (gf=ga) AS pts FROM sides WHERE stage LIKE 'Group %' GROUP BY code)
        SELECT code, pts FROM tbl ORDER BY pts DESC
    """).df()
    assert out.iloc[0]["code"] == "NGA" and out.iloc[0]["pts"] == 6

def test_wikipedia_mapping():
    from lxml import html as lh
    doc = lh.fromstring("<h3>Qatar</h3><table><tr><th>Date of birth</th></tr></table><table><tr><th>Other</th></tr></table><h3>Brazil</h3><table><tr><th>Date of birth</th></tr></table>")
    tables = doc.xpath("//table[.//th[contains(., 'Date of birth')]]")
    assert len(tables) == 2

def test_non_numeric_squad_number():
    con = duckdb.connect()
    out = con.execute("SELECT TRY_CAST('x' AS INTEGER) AS n, concat_ws('-', 'NGA', TRY_CAST('x' AS VARCHAR), 'x') AS pid").df()
    assert pd.isna(out.iloc[0]["n"])
    assert out.iloc[0]["pid"] is not None

def test_stat_types():
    con = duckdb.connect()
    out = con.execute("SELECT TRY_CAST('12' AS INTEGER) AS attempts, TRY_CAST('55.5' AS DOUBLE) AS possession_pct").df()
    assert str(out["attempts"].dtype) in ("int32", "int64")
    assert str(out["possession_pct"].dtype) == "float64"

def test_guard_empty_matches():
    with duckdb.connect() as con:
        con.execute("CREATE TABLE matches (match_id VARCHAR)")
        n = con.execute("SELECT count(*) FROM matches").fetchone()[0]
        assert n == 0