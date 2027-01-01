"""Silver layer: cleaned and deduplicated. Suspect values are flagged, not guessed."""
import json
from pathlib import Path

import duckdb

# Formats found in the data. Slash dates are day-first (some first parts exceed 12).
DATE = "try_strptime({c}, ['%Y-%m-%d', '%d/%m/%Y', '%d %b %Y'])::DATE"
MONEY = "TRY_CAST(replace({c}, '£', '') AS DECIMAL(10,2))"

SQL = f"""
CREATE OR REPLACE TABLE silver_branches AS
SELECT DISTINCT upper(trim(branch_id)) branch_id, trim(branch_name) branch_name,
       trim(area) area, CAST(opened_year AS INTEGER) opened_year
FROM bronze_branches;

CREATE OR REPLACE TABLE silver_members AS
SELECT DISTINCT
  upper(trim(member_id)) member_id,
  {DATE.format(c='join_date')} join_date,
  CASE regexp_replace(lower(age_band), '[^a-z0-9<+]', '', 'g')
    WHEN 'under12' THEN 'Under 12' WHEN '<12' THEN 'Under 12'
    WHEN '1217' THEN '12-17' WHEN '12to17' THEN '12-17'
    WHEN '1834' THEN '18-34' WHEN '18to34' THEN '18-34'
    WHEN '3559' THEN '35-59' WHEN '35to59' THEN '35-59'
    WHEN '60+' THEN '60+' WHEN '60plus' THEN '60+' END age_band,
  trim(membership_type) membership_type,
  upper(trim(home_branch_id)) home_branch_id,
  regexp_replace(upper(replace(postcode, ' ', '')), '(.{{3}})$', ' \\1') postcode
FROM bronze_members;

CREATE OR REPLACE TABLE silver_items AS
WITH x AS (SELECT *, lower(trim(split_part(classification, '/', 1))) f,
                  lower(trim(split_part(classification, '/', 2))) c FROM bronze_items)
SELECT DISTINCT upper(trim(item_id)) item_id, trim(title) title,
  CASE f WHEN 'book' THEN 'Book' WHEN 'dvd' THEN 'DVD' WHEN 'audiobook' THEN 'Audiobook' END item_format,
  CASE WHEN c = 'fiction' THEN 'Fiction' WHEN c LIKE 'non%fiction' THEN 'Non-fiction'
       WHEN c LIKE 'children%' THEN 'Children' WHEN c LIKE 'ref%' THEN 'Reference'
       WHEN c LIKE 'film%' THEN 'Film' END category,
  {MONEY.format(c='replacement_cost')} replacement_cost_gbp,
  upper(trim(home_branch_id)) home_branch_id
FROM x;

CREATE OR REPLACE TABLE silver_loans AS
WITH x AS (
  SELECT DISTINCT loan_id, upper(trim(member_id)) member_id, upper(trim(item_id)) item_id,
    upper(trim(branch_id)) branch_id,
    {DATE.format(c='loan_date')} loan_date, {DATE.format(c='due_date')} due_date,
    {DATE.format(c='return_date')} return_date, {MONEY.format(c='fine_charged')} fine_raw_gbp
  FROM bronze_loans)
SELECT x.*,
  CASE WHEN fine_raw_gbp BETWEEN 0 AND {{max_fine}} THEN fine_raw_gbp END fine_gbp,
    CAST(CASE WHEN fine_raw_gbp < 0 THEN -fine_raw_gbp
            WHEN fine_raw_gbp > {{max_fine}} THEN fine_raw_gbp / 100
            ELSE fine_raw_gbp END AS DECIMAL(10,2)) fine_corrected_gbp,
  coalesce(fine_raw_gbp < 0 OR fine_raw_gbp > {{max_fine}}, false) is_suspect_fine,
  coalesce(return_date < loan_date, false) is_return_before_loan,
  m.member_id IS NULL is_unknown_member,
  i.item_id IS NULL is_unknown_item,
  coalesce(loan_date < m.join_date, false) is_loan_before_join
FROM x
LEFT JOIN silver_members m USING (member_id)
LEFT JOIN silver_items i USING (item_id);
"""


def build_silver(config_path="config.json"):
    cfg = json.loads(Path(config_path).read_text())
    with duckdb.connect(cfg["db_path"]) as con:
        con.execute("BEGIN")
        con.execute(SQL.replace("{max_fine}", str(float(cfg["max_fine_gbp"]))))
        con.execute("COMMIT")


if __name__ == "__main__":
    build_silver()
