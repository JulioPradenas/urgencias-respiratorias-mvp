import pytest

from resp_mvp.bigquery_store import TABLE_MAPPING, load_local_tables


class FakeJob:
    output_rows = 5

    def result(self):
        return self


class FakeBQClient:
    def __init__(self):
        self.created = []
        self.loads = []

    def create_dataset(self, dataset_ref, exists_ok=True):
        self.created.append((dataset_ref, exists_ok))

    def load_table_from_file(self, handle, destination, job_config=None, location="US"):
        self.loads.append((destination, location, handle.read()))
        return FakeJob()


def test_load_local_tables_maps_aggregates_to_bronze_resp(tmp_path):
    for relative_path in TABLE_MAPPING:
        path = tmp_path / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"parquet")

    client = FakeBQClient()
    summary = load_local_tables(
        data_dir=tmp_path, project="proj", location="US", client=client
    )

    assert summary == {
        "bronze_resp.deis_weekly_service": 5,
        "bronze_resp.weather_weekly_region": 5,
        "bronze_resp.health_services": 5,
    }
    destinations = [item[0] for item in client.loads]
    assert "proj.bronze_resp.deis_weekly_service" in destinations
    assert any("proj.bronze_resp" in ref for ref, _ in client.created)


def test_load_local_tables_requires_project_and_files(tmp_path):
    with pytest.raises(ValueError):
        load_local_tables(data_dir=tmp_path, project=None, client=FakeBQClient())
    with pytest.raises(FileNotFoundError):
        load_local_tables(data_dir=tmp_path, project="p", client=FakeBQClient())
