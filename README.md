# IB9SR0 pipeline

1. `pip install -r requirements.txt`
2. Put the generated files in `data/raw/`
3. `python -m src.bronze`
4. `python -m pytest`

Assumption to confirm against the data: each run receives a full snapshot, so bronze tables are replaced.
