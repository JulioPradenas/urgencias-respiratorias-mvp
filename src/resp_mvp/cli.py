"""CLI for the respiratory emergency forecasting MVP."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from dataclasses import asdict, fields
from pathlib import Path

from resp_mvp.config import Settings, load_settings


def format_status(settings: Settings) -> str:
    values = asdict(settings)
    return "\n".join(f"{field.name}={values[field.name]}" for field in fields(settings))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="resp_mvp.cli")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("status", help="print non-secret configuration")

    fetch_parser = subparsers.add_parser(
        "fetch-deis", help="download the DEIS SADU weekly parquet (WAF-aware)"
    )
    fetch_parser.add_argument("--out-dir", type=Path, default=Path("data/raw"))
    fetch_parser.add_argument("--force", action="store_true")

    ingest_parser = subparsers.add_parser(
        "ingest", help="normalize DEIS raw data and fetch Open-Meteo daily weather"
    )
    ingest_parser.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    ingest_parser.add_argument("--force-weather", action="store_true")
    ingest_parser.add_argument("--end-date", default=None)

    aggregate_parser = subparsers.add_parser(
        "aggregate", help="build weekly DEIS and weather aggregates"
    )
    aggregate_parser.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    aggregate_parser.add_argument("--out-dir", type=Path, default=Path("data/aggregated"))

    load_parser = subparsers.add_parser(
        "load-bigquery", help="load weekly aggregates into BigQuery Sandbox bronze_resp"
    )
    load_parser.add_argument("--project", default=None)
    load_parser.add_argument("--data-dir", type=Path, default=Path("data"))
    load_parser.add_argument("--location", default=None)

    forecast_parser = subparsers.add_parser(
        "forecast", help="run probabilistic backtest and load forecasts to gold_resp"
    )
    forecast_parser.add_argument("--project", default=None)
    forecast_parser.add_argument("--data-dir", type=Path, default=Path("data"))
    forecast_parser.add_argument(
        "--export-dir", type=Path, default=Path("exports") / "tableau"
    )
    forecast_parser.add_argument("--holdout-weeks", type=int, default=52)
    forecast_parser.add_argument("--calibration-weeks", type=int, default=52)
    forecast_parser.add_argument("--seed", type=int, default=42)
    forecast_parser.add_argument(
        "--backend", choices=["auto", "lightgbm", "baseline"], default="auto"
    )
    forecast_parser.add_argument("--no-upload", action="store_true")

    alerts_parser = subparsers.add_parser(
        "alerts", help="build demand alerts and cold scenarios from T5 forecasts"
    )
    alerts_parser.add_argument("--project", default=None)
    alerts_parser.add_argument("--data-dir", type=Path, default=Path("data"))
    alerts_parser.add_argument(
        "--export-dir", type=Path, default=Path("exports") / "tableau"
    )
    alerts_parser.add_argument("--no-upload", action="store_true")

    args = parser.parse_args(argv)
    settings = load_settings()

    if args.command == "status":
        print(format_status(settings))
    elif args.command == "fetch-deis":
        from resp_mvp.sources.deis_download import download_deis

        summary = download_deis(args.out_dir, force=args.force)
        print(json.dumps(summary, indent=2))
    elif args.command == "ingest":
        from resp_mvp.ingest import run_ingest

        summary = run_ingest(
            raw_dir=args.raw_dir,
            start_year=settings.start_year,
            force_weather=args.force_weather,
            end_date=args.end_date,
        )
        print(json.dumps(summary, indent=2, default=str))
    elif args.command == "aggregate":
        from resp_mvp.aggregate import run_aggregate

        summary = run_aggregate(raw_dir=args.raw_dir, out_dir=args.out_dir)
        print(json.dumps(summary, indent=2))
    elif args.command == "load-bigquery":
        from resp_mvp.bigquery_store import load_local_tables

        project = args.project or settings.bigquery_project
        if not project:
            raise SystemExit("Set BIGQUERY_PROJECT in .env or pass --project")
        location = args.location or settings.bigquery_location
        summary = load_local_tables(
            data_dir=args.data_dir, project=project, location=location
        )
        print(json.dumps(summary, indent=2))
    elif args.command == "forecast":
        from resp_mvp.forecast_run import run_forecast

        project = args.project or settings.bigquery_project
        if not project:
            raise SystemExit("Set BIGQUERY_PROJECT in .env or pass --project")
        summary = run_forecast(
            project=project,
            data_dir=args.data_dir,
            export_dir=args.export_dir,
            holdout_weeks=args.holdout_weeks,
            calibration_weeks=args.calibration_weeks,
            seed=args.seed,
            backend=args.backend,
            location=settings.bigquery_location,
            upload=not args.no_upload,
        )
        print(json.dumps(summary, indent=2, default=str))
    elif args.command == "alerts":
        from resp_mvp.alerts_run import run_alerts_scenarios

        project = args.project or settings.bigquery_project
        if not project:
            raise SystemExit("Set BIGQUERY_PROJECT in .env or pass --project")
        summary = run_alerts_scenarios(
            project=project,
            data_dir=args.data_dir,
            export_dir=args.export_dir,
            location=settings.bigquery_location,
            upload=not args.no_upload,
        )
        print(json.dumps(summary, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
