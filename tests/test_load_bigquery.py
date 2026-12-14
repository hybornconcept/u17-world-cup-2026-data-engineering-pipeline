import json

from src import load_bigquery


def test_credentials_json_is_parsed_without_checking_it_as_a_path(monkeypatch):
    credentials_info = {"type": "service_account", "project_id": "test-project"}
    expected = object()

    def unexpected_path_check(_path):
        raise AssertionError("JSON credentials must not be checked as a path")

    monkeypatch.setattr(load_bigquery.Path, "exists", unexpected_path_check)
    monkeypatch.setattr(
        load_bigquery.service_account.Credentials,
        "from_service_account_info",
        lambda info: expected if info == credentials_info else None,
    )

    result = load_bigquery._credentials_from_value(json.dumps(credentials_info))

    assert result is expected


def test_credentials_file_path_is_still_supported(tmp_path, monkeypatch):
    credentials_path = tmp_path / "service-account.json"
    credentials_path.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(
        load_bigquery.service_account.Credentials,
        "from_service_account_file",
        lambda path: path,
    )

    result = load_bigquery._credentials_from_value(str(credentials_path))

    assert result == str(credentials_path)
