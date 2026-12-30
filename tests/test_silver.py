"""Run against the real data in data/raw."""
import duckdb
import pytest
import json

from src.bronze import load_bronze
from src.silver import build_silver


@pytest.fixture(scope="module")
def con():
    load_bronze()
    build_silver()
    with duckdb.connect(json.load(open("config.json"))["db_path"]) as c:
        yield c


def one(con, sql):
    return con.execute(sql).fetchone()[0]


@pytest.mark.parametrize("table,key", [("branches", "branch_id"), ("members", "member_id"),
                                       ("items", "item_id"), ("loans", "loan_id")])
def test_key_unique_and_none_lost(con, table, key):
    assert one(con, f"SELECT count(*) - count(DISTINCT {key}) FROM silver_{table}") == 0
    assert one(con, f"SELECT count(*) FROM silver_{table}") == one(
        con, f"SELECT count(DISTINCT upper(trim({key}))) FROM bronze_{table}")


@pytest.mark.parametrize("table,col", [("loans", "loan_date"), ("loans", "due_date"),
                                       ("loans", "return_date"), ("members", "join_date")])
def test_every_date_parsed(con, table, col):
    key = "loan_id" if table == "loans" else "member_id"
    assert one(con, f"SELECT count(DISTINCT {key}) FROM bronze_{table} WHERE {col} IS NOT NULL") == one(
        con, f"SELECT count(*) FROM silver_{table} WHERE {col} IS NOT NULL")


def test_categories_all_mapped(con):
    assert one(con, "SELECT count(*) FROM silver_members WHERE age_band IS NULL") == 0
    assert one(con, "SELECT count(*) FROM silver_items WHERE item_format IS NULL OR category IS NULL") == 0


def test_branches_exist(con):
    assert one(con, "SELECT count(*) FROM silver_loans WHERE branch_id NOT IN (SELECT branch_id FROM silver_branches)") == 0
