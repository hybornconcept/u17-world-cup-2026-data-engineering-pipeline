import pandas as pd


def test_dashboard_loads_from_bigquery_when_configured(monkeypatch):
    from app.views import shared

    expected = pd.DataFrame({"team_name": ["Test Nation"]})

    class FakeClient:
        def __init__(self, project, credentials):
            assert project == "test-project"
            assert credentials == "test-credentials"

        def get_table(self, table_id):
            assert table_id == "test-project.test_dataset.nations"
            return table_id

        def list_rows(self, table):
            assert table == "test-project.test_dataset.nations"
            return self

        def to_dataframe(self):
            return expected

    monkeypatch.setattr(
        shared,
        "_bigquery_settings",
        lambda: ("test-project", "test_dataset", {"type": "service_account"}),
    )
    monkeypatch.setattr(
        shared.service_account.Credentials,
        "from_service_account_info",
        lambda info: "test-credentials",
    )
    monkeypatch.setattr(shared.bigquery, "Client", FakeClient)
    shared.load.clear()
    try:
        pd.testing.assert_frame_equal(shared.load("nations"), expected)
    finally:
        shared.load.clear()
