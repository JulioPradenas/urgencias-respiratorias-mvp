"""Download the DEIS SADU weekly respiratory parquet (WAF-aware)."""

from __future__ import annotations

import os
from pathlib import Path

PARQUET_URL = (
    "https://datos.gob.cl/dataset/606ef5bb-11d1-475b-b69f-b980da5757f4/"
    "resource/ae6c9887-106d-4e98-8875-40bf2b836041/download/"
    "at_urg_respiratorio_semanal.parquet"
)
DICTIONARY_URL = (
    "https://datos.gob.cl/dataset/606ef5bb-11d1-475b-b69f-b980da5757f4/"
    "resource/27fbe340-0e74-465f-b9f9-488c3bf6533c/download/"
    "diccionario-de-datos-urgenciasrespiratoriasporsemana.xlsx"
)
DATASET_PAGE = (
    "https://datos.gob.cl/dataset/atenciones-de-urgencia-causas-respiratorias"
)
PARQUET_NAME = "deis_urgencias_respiratorias_semanal.parquet"
DICTIONARY_NAME = "diccionario_urgencias_respiratorias.xlsx"


def _find_chromium() -> str | None:
    explicit = os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE")
    if explicit and Path(explicit).exists():
        return explicit
    cache = Path.home() / "Library" / "Caches" / "ms-playwright"
    if not cache.exists():
        return None
    pattern = (
        "chromium-*/chrome-mac-arm64/"
        "Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing"
    )
    for candidate in sorted(cache.glob(pattern), reverse=True):
        if candidate.exists():
            return str(candidate)
    return None


def _try_plain_request(url: str, target: Path) -> bool:
    try:
        import requests

        response = requests.get(url, timeout=60)
        if response.status_code == 200 and len(response.content) > 1_000_000:
            target.write_bytes(response.content)
            return True
    except Exception:  # noqa: BLE001
        return False
    return False


def download_deis(out_dir: Path, force: bool = False, headless: bool = True) -> dict[str, object]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    parquet_path = out_dir / PARQUET_NAME
    dictionary_path = out_dir / DICTIONARY_NAME
    if parquet_path.exists() and parquet_path.stat().st_size > 1_000_000 and not force:
        return {
            "status": "cached",
            "parquet": str(parquet_path),
            "parquet_bytes": parquet_path.stat().st_size,
            "dictionary": str(dictionary_path) if dictionary_path.exists() else None,
        }

    if _try_plain_request(PARQUET_URL, parquet_path):
        if not dictionary_path.exists() or force:
            _try_plain_request(DICTIONARY_URL, dictionary_path)
        return {
            "status": "requests",
            "parquet": str(parquet_path),
            "parquet_bytes": parquet_path.stat().st_size,
            "dictionary": str(dictionary_path) if dictionary_path.exists() else None,
        }

    from playwright.sync_api import sync_playwright

    executable = _find_chromium()
    launch_kwargs: dict[str, object] = {"headless": headless, "args": ["--no-sandbox"]}
    if executable:
        launch_kwargs["executable_path"] = executable
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(**launch_kwargs)
        context = browser.new_context(accept_downloads=True)
        page = context.new_page()
        page.goto(DATASET_PAGE, wait_until="domcontentloaded", timeout=60_000)
        page.wait_for_timeout(6_000)
        parquet_response = context.request.get(PARQUET_URL, timeout=180_000)
        if not parquet_response.ok:
            browser.close()
            raise RuntimeError(
                f"DEIS parquet download failed: HTTP {parquet_response.status}"
            )
        parquet_path.write_bytes(parquet_response.body())
        if force or not dictionary_path.exists():
            dict_response = context.request.get(DICTIONARY_URL, timeout=60_000)
            if dict_response.ok:
                dictionary_path.write_bytes(dict_response.body())
        browser.close()
    return {
        "status": "playwright",
        "parquet": str(parquet_path),
        "parquet_bytes": parquet_path.stat().st_size,
        "dictionary": str(dictionary_path) if dictionary_path.exists() else None,
    }
