"""Runs the same case data and negative tests as verify.py, but against MySQL 8 (or MariaDB 10.5+).
Usage:  1) mysql -e "CREATE DATABASE edm"   2) mysql edm < ../DDL/insurance_edm_mysql.sql
        3) pip install pymysql               4) python3 verify_mysql.py
Connection settings come from the environment: MYSQL_HOST, MYSQL_USER, MYSQL_PASSWORD, MYSQL_DB (default edm)."""
import sqlite3, runpy, sys, os, io, contextlib, pymysql

HERE = os.path.dirname(os.path.abspath(__file__))
log = []
class Rec:                      # wraps the SQLite connection used by verify.py and records every successful INSERT
    def __init__(s, c): s.c = c
    def execute(s, q, p=()):
        r = s.c.execute(q, p)
        if q.lstrip().upper().startswith("INSERT"): log.append((q, tuple(p)))
        return r
    def __getattr__(s, n): return getattr(s.c, n)
_real = sqlite3.connect
sqlite3.connect = lambda *a, **k: Rec(_real(*a, **k))
sys.argv = [os.path.join(HERE, "verify.py"), os.path.join(HERE, "..", "DDL", "insurance_edm_sqlite.sql"), os.devnull]
with contextlib.redirect_stdout(io.StringIO()):
    g = runpy.run_path(os.path.join(HERE, "verify.py"))

m = pymysql.connect(host=os.environ.get("MYSQL_HOST", "localhost"), user=os.environ.get("MYSQL_USER", "root"),
                    password=os.environ.get("MYSQL_PASSWORD", ""), database=os.environ.get("MYSQL_DB", "edm"))
cur = m.cursor()
ok = 0
for q, p in log:
    try:
        cur.execute(q.replace("?", "%s"), p); m.commit(); ok += 1
    except Exception as e:
        m.rollback(); print("REJECTED", q[:60], "->", e)
cur.execute("SHOW TABLES"); tables = [r[0] for r in cur.fetchall()]
rows = 0
for t in tables:
    cur.execute(f"SELECT COUNT(*) FROM {t}"); rows += cur.fetchone()[0]
print(f"Case data: {ok}/{len(log)} inserts accepted | tables: {len(tables)} | rows: {rows}")
negs = next(v for v in g.values() if isinstance(v, list) and v and isinstance(v[0], dict) and str(v[0].get("id", "")).startswith("N"))
for n in negs:
    try:
        cur.execute(n["sql"]); m.commit(); print(n["id"], "PROBLEM: accepted")
    except Exception as e:
        m.rollback(); print(n["id"], "OK Rejected:", str(e)[:100])
