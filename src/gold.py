"""Gold layer: business-ready tables for Tableau, exported as CSV."""
import json
from pathlib import Path

import duckdb

# One row per loan with the fields every gold table needs.
BASE = """
CREATE OR REPLACE TEMP VIEW loan_facts AS
SELECT l.*, date_trunc('month', l.loan_date)::DATE loan_month,
  b.branch_name, b.area,
  coalesce(i.item_format, 'Unknown') item_format,
  coalesce(i.category, 'Unknown') category,
  i.replacement_cost_gbp,
  coalesce(m.age_band, 'Unknown') age_band,
  coalesce(m.membership_type, 'Unknown') membership_type,
  -- NULL (not counted) if unreturned or the return date is impossible
  CASE WHEN l.return_date IS NOT NULL AND NOT l.is_return_before_loan
       THEN l.return_date > l.due_date END is_late,
  -- "as of" is the latest date in the data, so it moves with each new load
  l.return_date IS NULL
    AND l.due_date < (SELECT max(return_date) FROM silver_loans) is_overdue_unreturned
FROM silver_loans l
LEFT JOIN silver_branches b USING (branch_id)
LEFT JOIN silver_items i USING (item_id)
LEFT JOIN silver_members m USING (member_id)
"""

MEASURES = """
  count(*) loans,
  count(is_late) returns_checked,
  count(*) FILTER (WHERE is_late) late_returns,
  coalesce(sum(fine_corrected_gbp), 0) fines_gbp,
  count(*) FILTER (WHERE fine_corrected_gbp IS NULL) loans_with_blank_fine,
  count(*) FILTER (WHERE is_overdue_unreturned) overdue_unreturned,
  coalesce(sum(replacement_cost_gbp) FILTER (WHERE is_overdue_unreturned), 0) overdue_value_gbp
"""

TABLES = {
    "gold_branch_month": "branch_id, branch_name, area, loan_month",
    "gold_item_type": "item_format, category",
    "gold_member_group": "age_band, membership_type",
}


def build_gold(config_path="config.json"):
    cfg = json.loads(Path(config_path).read_text())
    out = Path(cfg["export_dir"])
    out.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(cfg["db_path"]) as con:
        con.execute(BASE)
        for name, keys in TABLES.items():
            con.execute(f"CREATE OR REPLACE TABLE {name} AS "
                        f"SELECT {keys}, {MEASURES} FROM loan_facts GROUP BY {keys} ORDER BY {keys}")
            con.execute(f"COPY {name} TO '{(out / name).as_posix()}.csv' (HEADER)")


if __name__ == "__main__":
    build_gold()
