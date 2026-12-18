CSCI-GA.2433-001 Database Systems - Project Part II
Logical Schema Optimization and Unstructured Data Collection
Team: Danah Aldakheel (daa9833), Sara Bahakeem (smb10084), Henry Weisman (hpw2708)

CONTENTS
  Part2_Report.docx / .pdf   The report (start here)
  schema/                    insurance_hybrid_mysql.sql   - target logical schema, MySQL 8 / MariaDB 10.6+ (49 tables, views, triggers)
                             seed_data_mysql.sql          - 12,499 verified rows (Part I cases + data lake)
                             insurance_hybrid_sqlite.sql  - same model, SQLite test harness
                             insurance_hybrid.dbml        - editable model (dbdiagram.io)
                             post_load_checks.sql         - run after the seed: row counts for 49 tables + 80 foreign-key orphan checks
                             hybrid_query_h3_mysql.sql    - quote lineage query in MySQL syntax
  erd/                       ERDs (overview, full, focused views, License optimization), reference architecture, data flow (PNG/PDF/SVG)
  lake/                      The data lake: bronze/ (raw), silver/ (conformed), gold/ (curated), _catalog/ (catalog + data quality)
  azure/                     main.bicep (ADLS Gen2, MySQL Flexible Server, Data Factory, Key Vault), deploy.sh, Data Factory refresh pipeline
                             evidence/ = screenshots of the deployment on Azure for Students (resource group, lake containers, MySQL results)
  normalization/             Full normalization analysis of the 26 Part I tables (also reproduced as Appendix C of the report)
  src/                       Python sources: model2.py (schema + optimization log), gen2.py (DDL/ERD generator), lake.py (builds lake),
                             ingest_public.py (downloads public data), verify2.py (migration, regression, hybrid and constraint tests),
                             arch2.py (architecture diagrams); part1/ = Part I model and cases; raw/ = downloaded public files
  verification/              verification2_results.json

REPRODUCE (Python 3.10+, Graphviz for diagrams)
  cd src
  python3 ingest_public.py   # optional: re-download CDC PLACES, County Health Rankings, PubMed into raw/
  python3 lake.py            # rebuild ../lake from raw/
  python3 gen2.py            # regenerate DDL, DBML, ERDs into src/out/
  python3 verify2.py         # migrate Part I data, load lake, run all checks; writes out/verification2_results.json and seed SQL

DEPLOY TO AZURE (Azure CLI + mysql client, logged in with `az login`)
  bash azure/deploy.sh rg-insedm-p2 swedencentral
                             # creates resource group, deploys Bicep, uploads lake, loads schema + seed data, runs post-load checks
                             # Azure for Students allows few regions; MySQL was available to us in swedencentral
  Delete the resource group afterwards to stop charges.
  Deployed and verified 2026-11-18: resource group rg-insedm-p2-swe, MySQL 8.0.46-azure, 129/129 post-load checks OK.

DATA NOTES
  Public data (CDC PLACES 2024, County Health Rankings 2025, PubMed metadata) is real, downloaded 2026-11-18.
  Physician statements and wearable feeds are SYNTHETIC samples, labelled in every file; no real patient data is included.
