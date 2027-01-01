"""Gold totals must reconcile with silver."""
import json

import duckdb
import pytest

from src.bronze import load_bronze
from src.gold import TABLES, build_gold
from src.silver import build_silver


@pytest.fixture(scope="module")
def con():
    load_bronze()
    build_silver()
    build_gold()
    with duckdb.connect(json.load(open("config.json"))["db_path"]) as c:
        yield c


@pytest.mark.parametrize("table", TABLES)
def test_totals_match_silver(con, table):
    gold = con.execute(f"SELECT sum(loans), sum(fines_gbp) FROM {table}").fetchone()
    silver = con.execute("SELECT count(*), sum(fine_corrected_gbp) FROM silver_loans").fetchone()
    assert gold == silver
