from unittest.mock import patch

import pandas as pd
import pytest

from resp_mvp.ai_service import answer_question


class FakeResult:
    total_bytes_processed = 123

    def __iter__(self):
        return iter([{"total_services": 29}])


class FakeQuery:
    def result(self):
        return FakeResult()


class FakeBQClient:
    def __init__(self):
        self.sql = None

    def query(self, sql, **kwargs):
        self.sql = sql
        return FakeQuery()


def test_answer_question_returns_sql_and_rows():
    client = FakeBQClient()
    with patch(
        "resp_mvp.ai_service.generate_sql",
        return_value=(
            "SELECT COUNT(*) AS total_services FROM gold_resp.dim_health_service"
            "\nLIMIT 1000"
        ),
    ):
        result = answer_question("¿Cuántos servicios hay?", project="p", client=client)
    assert result["sql"].startswith("SELECT COUNT")
    assert result["rows"] == [{"total_services": 29}]
    assert result["row_count"] == 1


def test_answer_question_requires_project():
    with pytest.raises(ValueError):
        answer_question("hola", project="", client=FakeBQClient())


def test_answer_question_dataframe_friendly():
    client = FakeBQClient()
    with patch("resp_mvp.ai_service.generate_sql", return_value="SELECT 1\nLIMIT 1000"):
        result = answer_question("pregunta", project="p", client=client)
    assert pd.DataFrame(result["rows"]).shape == (1, 1)
