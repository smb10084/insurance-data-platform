CSCI-GA.2433-001 Database Systems - Project Part I - Modeling
Team: Danah Aldakheel (daa9833@nyu.edu), Sara Bahakeem (smb10084@nyu.edu), Henry Weisman (hpw2708@nyu.edu)

Part1_Report.docx               The report (open in Word; if the Contents page is blank, right-click it > Update Field)
ERD/ERD_logical_full.pdf        Logical ERD, all tables and attributes (IE / crow's-foot notation)
ERD/UML_conceptual_model.pdf    Conceptual model, UML class diagram (14 classes)
ERD/ERD_view_*.pdf              The ERD split into three views
ERD/EDA_architecture.pdf        Future-state enterprise data architecture
ERD/insurance_edm_ERD.drawio    EDITABLE ERD - open at https://app.diagrams.net (File > Open from > Device)
DDL/insurance_edm.dbml          EDITABLE ERD - paste into https://dbdiagram.io
DDL/insurance_edm_mysql.sql     DDL for MySQL 8 (the team's target DBMS); in Erwin Data Modeler use Reverse Engineer from a script file to get a native model
DDL/insurance_edm_postgresql.sql  Same DDL for PostgreSQL (alternative)
DDL/insurance_edm_sqlite.sql    DDL used by the verification prototype
verification/verify.py          Rebuilds the database and reruns every slide case:  python3 verify.py
verification/verify_mysql.py   Loads the same cases into MySQL and reruns the negative tests (see the header for setup)
verification/mysql_run_output.txt  Console output of the MySQL run (MariaDB 10.11): 226/226 rows loaded, N1 to N7 rejected
verification/verification_results.json  Output of the last run
verification/model.py, gen.py, gen_drawio.py  Model source and generators
