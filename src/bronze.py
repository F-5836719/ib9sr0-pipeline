"""Bronze layer: load every raw file as it arrived, plus load information."""
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import duckdb

READERS = {
    # all_varchar: keep CSV values as text so bad values survive until silver
    ".csv": "read_csv(?, header=true, all_varchar=true)",
    ".json": "read_json_auto(?)",
}


def table_name(path):
    return "bronze_" + re.sub(r"\W+", "_", path.stem.lower())


def load_bronze(config_path="config.json"):
    cfg = json.loads(Path(config_path).read_text())
    files = sorted(p for p in Path(cfg["raw_dir"]).iterdir() if p.suffix.lower() in READERS)
    if not files:
        raise FileNotFoundError(f"No CSV or JSON files in {cfg['raw_dir']}")
    names = [table_name(p) for p in files]
    if len(names) != len(set(names)):
        raise ValueError(f"Two files map to the same table name: {names}")

    loaded_at = datetime.now(timezone.utc).isoformat()
    counts = {}
    with duckdb.connect(cfg["db_path"]) as con:
        con.execute("BEGIN")
        for path, name in zip(files, names):
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            # CREATE OR REPLACE means a second run replaces rows instead of appending
            con.execute(
                f"CREATE OR REPLACE TABLE {name} AS "
                f"SELECT *, ? AS _source_file, ? AS _file_hash, ? AS _loaded_at "
                f"FROM {READERS[path.suffix.lower()]}",
                [path.name, digest, loaded_at, str(path)],
            )
            counts[name] = con.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
        con.execute("COMMIT")
    return counts


if __name__ == "__main__":
    for name, rows in load_bronze().items():
        print(f"{name}: {rows} rows")
