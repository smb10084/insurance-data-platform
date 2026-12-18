aldakheel_bahakeem_weisman_p3_su26
NYU CSCI-GA.2433-001 Database Systems, Project Part III
Team: Danah Aldakheel, Sara Bahakeem, Henry Weisman

Part3_Report.docx / .pdf   The report (start here)
schema/                    insurance_physical_mysql.sql   physical schema for MySQL 8.0 (indexes, partitions, summary tables, procedures, events, triggers)
                           seed_data_p3_mysql.sql         verified case data plus ML outputs
                           post_load_checks_p3.sql        160 checks (all OK on MySQL 8.0.46)
                           insurance_physical_sqlite.sql  test harness version
                           insurance_physical.dbml        model for dbdiagram.io
erd/                       final ERDs, normalization views, ML governance, reference architecture, ML lifecycle
usecases/                  UML use case diagram, BPMN 2.0 quote-to-policy process, UML sequence diagram, use case catalogue
lake/                      data lake (Part II zones plus silver/parquet, gold/parquet, gold/ml, gold/models, catalog additions)
azure3/                    deploy_p3.sh (Azure Cloud Shell), p3_queries_mysql.sql, synapse_serverless.sql
                           evidence/ = screenshots of the Azure run on 2026-11-22 (Section 8.1)
verification/              verification3_results.json
src/                       all code; src/ml (model training), src/physical (benchmark), src/report (report builder)
part2_reference/           Part II schema, ERDs, Azure kit and normalization tables, kept for traceability

Rebuild everything:  bash src/run_all.sh            (add --no-bench to skip the MySQL benchmark)
Deploy to Azure:     bash azure3/deploy_p3.sh rg-insedm-p2-swe --synapse   (optional --bench)
                     Deployed and verified 2026-11-22: 160/160 post-load checks OK on MySQL 8.0.46-azure; Synapse queries A-C run.
Python 3.10+, pandas, numpy, scikit-learn, pyarrow, matplotlib, graphviz; MySQL 8.0 client for the benchmark.
Benchmark rows are synthetic (labelled SYNTHETIC) and are used only to test access paths.
