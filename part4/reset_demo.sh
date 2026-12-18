#!/usr/bin/env bash
# Rebuild the demo database from the Part III deliverable, then apply Part IV migrations and reference data.
# usage: bash part4/reset_demo.sh  (needs a local MySQL/MariaDB; root access through the socket)
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; P3="$HERE/../part3/schema"
DB="${DB_NAME:-insurance_p3}"
mysql -uroot -e "DROP DATABASE IF EXISTS $DB; CREATE DATABASE $DB CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;
  CREATE USER IF NOT EXISTS 'app'@'localhost' IDENTIFIED BY 'apppw'; GRANT ALL ON $DB.* TO 'app'@'localhost'; GRANT ALL ON \`test\\_%\`.* TO 'app'@'localhost';"
mysql -uroot "$DB" < "$P3/insurance_physical_mysql.sql"
mysql -uroot "$DB" < "$P3/seed_data_p3_mysql.sql"
mysql -uroot "$DB" < "$P3/post_load_checks_p3.sql" | grep -c "OK" | xargs echo "Part III post-load checks OK:"
# lake: start again from the Part III lake (the CHR 2026 file is landed during the demo, not before)
rm -rf "$HERE/lake" && cp -r "$HERE/../part3/lake" "$HERE/lake"
cd "$HERE/app"
python3 manage.py migrate --noinput
python3 manage.py seed_part4
python3 manage.py collectstatic --noinput >/dev/null
echo "ready: python3 manage.py runserver   (new data release to land: part4/data_release/)"
