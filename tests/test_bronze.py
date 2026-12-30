import csv
import json

from src.bronze import load_bronze


def make_project(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    with open(raw / "sample.csv", "w", newline="") as f:
        # includes a duplicate, a blank and a quoted line break
        csv.writer(f).writerows([["id", "note"], ["1", "a"], ["1", "a"], ["2", ""], ["3", "x\ny"]])
    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps({"raw_dir": str(raw), "db_path": str(tmp_path / "t.duckdb")}))
    return raw, cfg


def test_row_count_matches_source(tmp_path):
    raw, cfg = make_project(tmp_path)
    with open(raw / "sample.csv", newline="") as f:
        expected = sum(1 for _ in csv.reader(f)) - 1  # counted without DuckDB
    assert load_bronze(cfg)["bronze_sample"] == expected


def test_rerun_gives_same_counts(tmp_path):
    _, cfg = make_project(tmp_path)
    assert load_bronze(cfg) == load_bronze(cfg)
