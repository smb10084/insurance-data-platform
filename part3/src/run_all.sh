#!/usr/bin/env bash
# Project Part III - rebuild every artifact from the sources, in dependency order.
# Needs Python 3.10+ with pandas, scikit-learn, pyarrow, joblib, matplotlib, pymysql; Graphviz; rsvg-convert; mmdc (Mermaid CLI);
# and, for the benchmark only, a MySQL 8.0 server (pass --socket or --host/--user/--password through to bench3.py).
set -euo pipefail
cd "$(dirname "$0")"
python3 gen2.py   > /dev/null            # Part II schema (input to the migration)
python3 gen3.py                          # Part III final + physical schema, DBML, ERDs, dictionary
python3 ml/train3.py | tail -3           # model v2.0 -> lake/gold/ml, lake/gold/models, ml/figures, ml/ml_results.json
python3 lake3.py                         # Parquet zone, catalog additions, lineage, data quality
python3 verify3.py | tail -3             # migrate, lossless proof, regression, constraint tests, ML load, seed + post-load SQL
python3 arch3.py > /dev/null             # architecture diagrams
python3 usecases/diagrams3.py            # use case diagram, BPMN, sequence diagram
if [ "${1:-}" != "--no-bench" ]; then python3 physical/bench3.py "$@" | tail -4; fi
