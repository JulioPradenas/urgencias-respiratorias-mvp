from unittest.mock import MagicMock

import pytest

from resp_mvp.text_to_sql import build_prompt, generate_sql, validate_read_only_sql


def test_valid_select_gets_limit():
    result = validate_read_only_sql(
        "SELECT health_service_name FROM gold_resp.dim_health_service"
    )
    assert result.endswith("LIMIT 1000")


def test_cte_is_allowed():
    sql = (
        "WITH totals AS (SELECT region_name, SUM(consultations_total_respiratory) AS n "
        "FROM gold_resp.f_urgencias_semanal GROUP BY region_name) "
        "SELECT * FROM totals"
    )
    result = validate_read_only_sql(sql)
    assert result.strip().startswith("WITH")
    assert result.endswith("LIMIT 1000")


def test_existing_limit_kept_and_excessive_rejected():
    assert validate_read_only_sql("SELECT * FROM t LIMIT 25").strip() == (
        "SELECT * FROM t LIMIT 25"
    )
    with pytest.raises(ValueError):
        validate_read_only_sql("SELECT * FROM t LIMIT 1001")


def test_dml_and_multiple_statements_rejected():
    bad_statements = [
        "DELETE FROM gold_resp.f_urgencias_semanal",
        "UPDATE t SET a = 1",
        "INSERT INTO t VALUES (1)",
        "DROP TABLE t",
        "COPY t FROM 's3://bucket/key'",
        "SELECT 1; SELECT 2",
        "SELECT 1; DROP TABLE t",
        "  WITH x AS (SELECT 1) INSERT INTO t SELECT * FROM x",
        "",
    ]
    for sql in bad_statements:
        with pytest.raises(ValueError):
            validate_read_only_sql(sql)


def test_comments_and_string_literals():
    for sql in ("SELECT 1 -- drop table t", "/* comment */ SELECT 1"):
        with pytest.raises(ValueError):
            validate_read_only_sql(sql)
    sql = "SELECT * FROM t WHERE scenario = 'normal; DROP TABLE x'"
    assert validate_read_only_sql(sql).endswith("LIMIT 1000")


def test_build_prompt_contains_question_and_schema():
    prompt = build_prompt("¿Cuál es el MAE?", "gold_resp.forecast_metrics(mae FLOAT64)")
    assert "¿Cuál es el MAE?" in prompt
    assert "forecast_metrics" in prompt
    assert "BigQuery Standard SQL" in prompt


def test_generate_sql_requires_api_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(RuntimeError):
        generate_sql("pregunta", "gold_resp.dim_health_service(health_service_code STRING)")


def test_generate_sql_uses_client_and_validates():
    client = MagicMock()
    client.models.generate_content.return_value = MagicMock(
        text="```sql\nSELECT health_service_code FROM gold_resp.dim_health_service\n```"
    )
    sql = generate_sql(
        "¿Cuántos servicios hay?", "gold_resp.dim_health_service", client=client
    )
    assert sql.startswith("SELECT health_service_code")
    assert sql.endswith("LIMIT 1000")


def test_generate_sql_rejects_unsafe_response():
    client = MagicMock()
    client.models.generate_content.return_value = MagicMock(
        text="DROP TABLE gold_resp.dim_health_service"
    )
    with pytest.raises(ValueError):
        generate_sql("borra todo", "gold_resp.dim_health_service", client=client)
