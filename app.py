"""Streamlit dashboard + Gemini text-to-SQL AI layer for respiratory emergencies."""

from __future__ import annotations

import hmac
import json
import os
from typing import Any

import pandas as pd
import streamlit as st

from resp_mvp.ai_service import GOLD_SCHEMA, SUGGESTED_QUESTIONS, answer_question
from resp_mvp.config import load_settings


def _load_secrets() -> dict[str, Any]:
    try:
        return dict(st.secrets)
    except Exception:
        return {}


def _read_dotenv(path: str = ".env") -> dict[str, str]:
    values: dict[str, str] = {}
    if not os.path.exists(path):
        return values
    for raw_line in open(path, encoding="utf-8"):
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def _apply_public_env(secrets: dict[str, Any]) -> None:
    dotenv_values = _read_dotenv()
    for key in ("GEMINI_API_KEY", "BIGQUERY_PROJECT", "BIGQUERY_LOCATION", "START_YEAR"):
        value = secrets.get(key)
        if value is None:
            value = dotenv_values.get(key)
        if value is not None and not os.environ.get(key):
            os.environ[key] = str(value)


def _service_account_json(secrets: dict[str, Any]) -> str:
    info = secrets.get("gcp_service_account")
    if not info:
        return ""
    return json.dumps(dict(info), sort_keys=True)


@st.cache_resource
def _get_bq_client(project: str, service_account_json: str) -> Any:
    from google.cloud import bigquery

    if service_account_json:
        from google.oauth2 import service_account

        info = json.loads(service_account_json)
        credentials = service_account.Credentials.from_service_account_info(
            info,
            scopes=["https://www.googleapis.com/auth/cloud-platform"],
        )
        return bigquery.Client(project=project, credentials=credentials)
    return bigquery.Client(project=project)


@st.cache_data(ttl=600)
def query_df(project: str, sql: str, service_account_json: str) -> pd.DataFrame:
    client = _get_bq_client(project, service_account_json)
    return client.query(sql).to_dataframe()


def _fmt_int(value: float | int) -> str:
    return f"{int(value):,}".replace(",", ".")


secrets = _load_secrets()
_apply_public_env(secrets)
settings = load_settings()
service_account_json = _service_account_json(secrets)

st.set_page_config(
    page_title="Urgencias respiratorias Chile - Pronóstico probabilístico",
    layout="wide",
)

st.title("Urgencias respiratorias Chile - Pronóstico probabilístico")
st.caption(
    "Datos públicos DEIS SADU + Open-Meteo · BigQuery Sandbox · dbt · "
    "LightGBM cuantílico calibrado · alertas y escenarios de frío"
)

app_password = str(secrets.get("APP_PASSWORD", "")).strip()
if app_password and not st.session_state.get("authenticated"):
    st.subheader("Acceso restringido")
    entered = st.text_input("Clave de acceso", type="password")
    if st.button("Entrar"):
        if hmac.compare_digest(entered, app_password):
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error("Clave incorrecta")
    st.stop()

project = settings.bigquery_project
with st.sidebar:
    st.subheader("Configuración")
    st.write(f"**Proyecto BigQuery:** `{project or 'no configurado'}`")
    st.write(f"**Ubicación:** `{settings.bigquery_location}`")
    st.write(f"**Año inicio:** `{settings.start_year}`")
    st.markdown("**Guardarraíles activos (capa IA)**")
    st.markdown(
        "- Solo `SELECT` / `WITH ... SELECT`\n"
        "- Sin DML/DDL\n"
        "- Sin múltiples sentencias\n"
        "- Sin comentarios SQL\n"
        "- `LIMIT 1000` automático\n"
        "- Máx. 50 MB facturados por consulta"
    )
    st.divider()
    st.caption(
        "Limitación: 'saturación' se aproxima como exceso sobre línea base "
        "estacional. No es diagnóstico médico."
    )

dashboard_tab, ai_tab = st.tabs(["Dashboard", "Capa IA Gemini"])

with dashboard_tab:
    if not project:
        st.error("Configura BIGQUERY_PROJECT en .env antes de usar el dashboard.")
        st.stop()
    with st.spinner("Cargando datos gold desde BigQuery Sandbox..."):
        urgencias = query_df(
            project,
            "SELECT * FROM `" + project + ".gold_resp.f_urgencias_semanal`",
            service_account_json,
        )
        forecast = query_df(
            project,
            "SELECT * FROM `" + project + ".gold_resp.urgencias_forecast`",
            service_account_json,
        )
        alerts = query_df(
            project,
            "SELECT * FROM `" + project + ".gold_resp.alertas_semanales`",
            service_account_json,
        )
        comparison = query_df(
            project,
            "SELECT * FROM `" + project + ".gold_resp.forecast_model_comparison`",
            service_account_json,
        )
        scenarios = query_df(
            project,
            "SELECT * FROM `" + project + ".gold_resp.escenarios_demanda`",
            service_account_json,
        )
        cold = query_df(
            project,
            "SELECT * FROM `" + project + ".gold_resp.cold_response`",
            service_account_json,
        )

    complete = urgencias[~urgencias["is_partial_week"].fillna(False)].copy()
    calibrated = comparison[
        (comparison["variant"] == "lightgbm_calibrated")
        & (comparison["horizon"] == "all")
    ]
    mae_global = (
        float(calibrated["mae"].iloc[0]) if len(calibrated) else float("nan")
    )
    latest_week = (
        complete["week_start_date"].max() if len(complete) else "n/d"
    )
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Servicios", _fmt_int(urgencias["health_service_code"].nunique()))
    col2.metric("Semanas", _fmt_int(complete["week_index"].nunique()))
    col3.metric(
        "Consultas J00-J98",
        _fmt_int(complete["consultations_total_respiratory"].sum()),
    )
    col4.metric("MAE global", f"{mae_global:,.1f}")
    st.caption(f"Última semana completa: {latest_week}")

    st.subheader("Evolución nacional de consultas respiratorias")
    trend = (
        complete.groupby("week_start_date", as_index=False)[
            "consultations_total_respiratory"
        ]
        .sum()
        .sort_values("week_start_date")
        .set_index("week_start_date")
    )
    st.line_chart(trend, height=300)

    left, right = st.columns([1.4, 1])
    with left:
        st.subheader("Top 10 servicios en la última semana completa")
        latest_week_index = int(complete["week_index"].max())
        latest_services = (
            complete[complete["week_index"] == latest_week_index]
            .groupby("health_service_name", as_index=False)[
                "consultations_total_respiratory"
            ]
            .sum()
            .sort_values("consultations_total_respiratory", ascending=False)
            .head(10)
            .set_index("health_service_name")
        )
        st.bar_chart(latest_services, height=330)
    with right:
        st.subheader("Niveles de alerta del último origen")
        latest_origin = int(alerts["origin_week_index"].max())
        latest_alerts = alerts[alerts["origin_week_index"] == latest_origin].copy()
        counts = (
            latest_alerts["alert_level"]
            .value_counts()
            .reindex(["roja", "naranja", "amarilla", "verde"], fill_value=0)
            .rename_axis("alert_level")
            .to_frame("count")
        )
        st.bar_chart(counts, height=330, color="#E15759")

    st.subheader("Pronóstico probabilístico por servicio")
    service_map = (
        urgencias.sort_values("week_index")
        .drop_duplicates("health_service_code", keep="last")
        .set_index("health_service_code")["health_service_name"]
        .to_dict()
    )
    options = sorted(service_map)
    default_service = options[0] if options else None
    selected_code = st.selectbox(
        "Servicio de Salud",
        options,
        index=0 if default_service else None,
        format_func=lambda code: f"{code} — {service_map.get(code, code)}",
        key="forecast_service",
    )
    selected_horizon = st.selectbox(
        "Horizonte (semanas)", [1, 2, 3, 4], index=0, key="forecast_horizon"
    )
    if selected_code:
        chart_df = forecast[
            (forecast["health_service_code"].astype(str) == str(selected_code))
            & (forecast["horizon"] == selected_horizon)
        ].sort_values("target_week_index")
        if len(chart_df):
            chart_df = chart_df.set_index("target_week_index")[
                ["actual", "p10", "p50", "p90", "p95"]
            ]
            st.line_chart(chart_df, height=320)
            selected_metrics = comparison[
                (comparison["variant"] == "lightgbm_calibrated")
                & (comparison["horizon"] == str(selected_horizon))
            ]
            if len(selected_metrics):
                st.caption(
                    f"Horizonte {selected_horizon}: MAE "
                    f"{selected_metrics['mae'].iloc[0]:,.1f} · pinball "
                    f"{selected_metrics['pinball_loss'].iloc[0]:,.1f} · cobertura "
                    f"P10–P90 {selected_metrics['coverage_p10_p90'].iloc[0]:.2f}"
                )
        else:
            st.info("Sin pronóstico de holdout para ese servicio/horizonte.")

    st.subheader("Escenarios de frío (último origen)")
    scenario_latest = scenarios[
        scenarios["origin_week_index"] == int(scenarios["origin_week_index"].max())
    ]
    if selected_code:
        scenario_service = scenario_latest[
            (scenario_latest["health_service_code"].astype(str) == str(selected_code))
            & (scenario_latest["horizon"] == selected_horizon)
        ]
        st.dataframe(
            scenario_service.sort_values("scenario")[
                [
                    "scenario",
                    "uplift_factor",
                    "expected_p50",
                    "expected_p90",
                    "expected_p95",
                ]
            ],
            hide_index=True,
            width="stretch",
        )

    st.subheader("Comparación de modelos")
    st.dataframe(
        comparison.sort_values(["variant", "horizon"]),
        hide_index=True,
        width="stretch",
    )

    st.subheader("Alertas priorizadas (último origen)")
    st.dataframe(
        latest_alerts.sort_values("p90_baseline_ratio", ascending=False)[
            [
                "health_service_name",
                "horizon",
                "target_epi_week",
                "p50",
                "p90",
                "p95",
                "baseline_expected",
                "p90_baseline_ratio",
                "alert_level",
            ]
        ],
        hide_index=True,
        width="stretch",
    )
    st.caption(
        "Datos públicos DEIS + Open-Meteo. Escenarios de frío observacionales, "
        "no causales. Alertas en etapa de diseño; precisión aún baja."
    )

with ai_tab:
    st.subheader("Capa IA con Gemini")
    st.caption(
        "Gemini traduce preguntas de negocio a SQL de solo lectura sobre gold_resp. "
        "Los guardarraíles rechazan DML/DDL, múltiples sentencias y comentarios; "
        "si falta LIMIT agrega LIMIT 1000."
    )
    if not project:
        st.error("Configura BIGQUERY_PROJECT en .env antes de usar la capa IA.")
    else:
        if "result" not in st.session_state:
            st.session_state.result = None
        if "error" not in st.session_state:
            st.session_state.error = None
        st.markdown("**Pregunta en lenguaje natural**")
        example = st.selectbox(
            "Preguntas prediseñadas",
            SUGGESTED_QUESTIONS,
            index=None,
            placeholder="Elige una pregunta de ejemplo...",
        )
        typed = st.text_input(
            "¿O prefieres escribir tu propia pregunta?",
            value="",
            placeholder="Escribe aquí tu pregunta (deja vacío para usar la de ejemplo)",
        )
        question = (typed or example or "").strip()
        col1, col2 = st.columns([1, 5])
        with col1:
            ask_clicked = st.button("Preguntar", type="primary", width="stretch")
        with col2:
            clear_clicked = st.button("Limpiar", width="content")
        if clear_clicked:
            st.session_state.result = None
            st.session_state.error = None
        if ask_clicked:
            if not question:
                st.session_state.result = None
                st.session_state.error = (
                    "Selecciona una pregunta de ejemplo o escribe tu propia pregunta."
                )
            else:
                with st.spinner(
                    "Generando SQL con Gemini y ejecutando en BigQuery Sandbox..."
                ):
                    try:
                        client = _get_bq_client(project, service_account_json)
                        st.session_state.result = answer_question(
                            question, project=project, client=client
                        )
                        st.session_state.error = None
                    except Exception as exc:
                        st.session_state.result = None
                        st.session_state.error = f"{type(exc).__name__}: {exc}"
        if st.session_state.error:
            st.error(st.session_state.error)
            st.info(
                "Si es error 429/503 de Gemini, es límite de cuota diaria o alta "
                "demanda del modelo; reintenta más tarde o usa otra API key."
            )
        if st.session_state.result:
            result = st.session_state.result
            st.markdown("### SQL generado")
            st.code(result["sql"], language="sql")
            st.success(
                f"Guardarraíl OK · {result['row_count']} filas devueltas · "
                f"BigQuery procesó {result['bytes_processed']} bytes"
            )
            if result["rows"]:
                st.dataframe(pd.DataFrame(result["rows"]), width="stretch")
            else:
                st.warning(
                    "La consulta se ejecutó pero devolvió 0 filas. Puede ser un "
                    "filtro de valor categórico o una tabla vacía."
                )
        with st.expander("Esquema gold_resp disponible para Gemini"):
            st.code(GOLD_SCHEMA, language="text")
        with st.expander("Pruebas de guardarraíl (ejemplos)"):
            st.markdown(
                "- `DROP TABLE gold_resp.dim_health_service` → rechazado\n"
                "- `SELECT 1; SELECT 2` → rechazado\n"
                "- `SELECT 1 -- comentario` → rechazado\n"
                "- `SELECT * FROM gold_resp.dim_health_service` → permitido con LIMIT 1000"
            )
