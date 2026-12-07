import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import pytest
from src import config, fetch

ROOT = Path(__file__).resolve().parents[1]


def test_no_pasted_entity_markup_anywhere_in_code():
    """A pasted entity annotation once corrupted the ESPN URL and the output folder name. Never again."""
    for f in [*ROOT.glob("src/*.py"), *ROOT.glob("app/*.py"), *ROOT.glob("tests/*.py")]:
        if f.name == "test_project.py":
            continue
        text = f.read_text(encoding="utf-8")
        assert "entity-" not in text and "\u3010" not in text, f"annotation markup found in {f.name}"
    assert config.LEAGUE_SLUG == "fifa.world.u17" and config.RAW_ESPN_DIR.name == "espn"
    assert config.LEAGUE_SLUG in fetch.BASE and config.LEAGUE_SLUG.isascii()


class _Seq(BaseHTTPRequestHandler):
    statuses, hits = [], []

    def do_GET(self):
        code = self.statuses.pop(0)
        self.hits.append(code)
        self.send_response(code)
        self.end_headers()
        self.wfile.write(b"{}")

    def log_message(self, *a):
        pass


def _session_against(statuses, monkeypatch):
    monkeypatch.setattr("urllib3.util.retry.time.sleep", lambda s: None)
    _Seq.statuses, _Seq.hits = list(statuses), []
    srv = HTTPServer(("127.0.0.1", 0), _Seq)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    s = fetch.get_session()
    s.mount("http://", s.get_adapter("https://"))  # same retry policy, plain http for the test server
    return s, f"http://127.0.0.1:{srv.server_port}/x", srv


def test_permanent_client_error_is_not_retried(monkeypatch):
    s, url, srv = _session_against([400, 200], monkeypatch)
    r = s.get(url)
    srv.shutdown()
    assert r.status_code == 400 and _Seq.hits == [400]


def test_server_error_is_retried_until_success(monkeypatch):
    s, url, srv = _session_against([503, 503, 200], monkeypatch)
    r = s.get(url)
    srv.shutdown()
    assert r.status_code == 200 and _Seq.hits == [503, 503, 200]


# ---- integration: runs on the real raw files when they are present --------------------------------------------------
RAW = config.RAW_ESPN_DIR
needs_raw = pytest.mark.skipif(not list(RAW.glob("summary_*.json")), reason="raw ESPN files not downloaded")


@pytest.fixture(scope="module")
def tables():
    from src import transform
    return transform.build()


@needs_raw
def test_every_critical_data_quality_check_passes(tables):
    q = tables["data_quality"]
    failed = q[(q.severity == "critical") & ~q.passed]
    assert failed.empty, failed.to_string()


@needs_raw
def test_totals_agree_across_tables(tables):
    fm = tables["matches"][tables["matches"].is_final]
    scored = int(fm.home_score.sum() + fm.away_score.sum())
    ev = tables["events"]
    assert int(ev.type.isin(["Goal", "Penalty goal", "Own goal"]).sum()) == scored
    assert int(tables["nations"].gf.sum()) == scored
    assert int(tables["players"].goals.sum()) == int(ev.type.isin(["Goal", "Penalty goal"]).sum())
    assert tables["goal_timing"].goals.sum() == scored


@needs_raw
def test_shape_and_keys(tables):
    n, p = tables["nations"], tables["players"]
    assert len(n) == 48 and n.nation_code.is_unique and p.player_id.is_unique
    assert (n.groupby("group_letter").size() == 4).all()
    assert set(tables["matches"].stage) >= {"Group stage"} and tables["matches"].group_letter[tables["matches"].stage == "Group stage"].notna().all()
    assert (p.loc[p.position_group != "GK", "save_pct"].isna()).all(), "goalkeeping stats belong to keepers only"
    assert tables["matches"][tables["matches"].status == "STATUS_FINAL_PEN"].home_score.notna().all(), "penalty-shootout matches are finished matches"


@needs_raw
def test_group_ranks_match_espn_when_standings_file_exists(tables):
    from src import quality
    f = RAW / "standings.json"
    if not f.exists():
        pytest.skip("no standings file")
    pts, rank, n = quality.compare_standings(tables["nations"], f)
    assert pts == n and rank == n
