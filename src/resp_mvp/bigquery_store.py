"""BigQuery Sandbox loader for the aggregated respiratory emergency tables."""

from __future__ import annotations

from pathlib import Path
from typing import Any

TABLE_MAPPING = {
    Path("aggregated/deis_weekly_service.parquet"): (
        "bronze_resp",
        "deis_weekly_service",
    ),
    Path("aggregated/weather_weekly_region.parquet"): (
        "bronze_resp",
        "weather_weekly_region",
    ),
    Path("aggregated/health_services.parquet"): ("bronze_resp", "health_services"),
}
DATASET_ID = "bronze_resp"


def _resolve_client(client: Any, project: str) -> tuple[Any, Any]:
    if client is not None:
        try:
            from google.cloud import bigquery as bq_module
        except ImportError:
            bq_module = None
        return client, bq_module
    try:
        from google.cloud import bigquery
    except ImportError as exc:
        raise RuntimeError(
            'google-cloud-bigquery is not installed; run: pip install -e ".[bigquery]"'
        ) from exc
    return bigquery.Client(project=project), bigquery


def load_parquet_to_table(
    local_path: Path,
    project: str,
    dataset_id: str = DATASET_ID,
    table_id: str | None = None,
    client: Any = None,
    location: str = "US",
) -> int:
    path = Path(local_path)
    if not path.exists():
        raise FileNotFoundError(f"local parquet not found: {path}")
    if not table_id:
        table_id = path.stem
    client, bigquery = _resolve_client(client, project)
    dataset_ref = f"{project}.{dataset_id}"
    client.create_dataset(dataset_ref, exists_ok=True)
    job_config = None
    if bigquery is not None:
        job_config = bigquery.LoadJobConfig(
            source_format=bigquery.SourceFormat.PARQUET,
            write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
            autodetect=True,
        )
    with path.open("rb") as handle:
        job = client.load_table_from_file(
            handle,
            f"{project}.{dataset_id}.{table_id}",
            job_config=job_config,
            location=location,
        )
        job.result()
    return int(getattr(job, "output_rows", 0) or 0)


def load_local_tables(
    data_dir: Path = Path("data"),
    project: str | None = None,
    location: str = "US",
    client: Any = None,
) -> dict[str, int]:
    if not project:
        raise ValueError("BIGQUERY_PROJECT or --project is required")
    data_dir = Path(data_dir)
    summary: dict[str, int] = {}
    for relative_path, (dataset_id, table_id) in TABLE_MAPPING.items():
        path = data_dir / relative_path
        rows = load_parquet_to_table(
            path,
            project=project,
            dataset_id=dataset_id,
            table_id=table_id,
            client=client,
            location=location,
        )
        summary[f"{dataset_id}.{table_id}"] = rows
    return summary
