#!/usr/bin/env bash
# Project Part III - deploy the physical database and the Big Data analytics layer on the Part II Azure landing zone.
# Run in Azure Cloud Shell (bash) from the unzipped archive:   bash azure3/deploy_p3.sh [resource-group] [--synapse] [--bench]
#   default resource group: rg-insedm-p2-swe (created in Part II). Reuses its MySQL Flexible Server and ADLS Gen2 lake.
#   --synapse  also creates an Azure Synapse workspace (serverless SQL only, pay per TB scanned) for synapse_serverless.sql
#   --bench    also runs the physical-design benchmark against Azure MySQL (creates database 'bench', about 2.5 M rows, ~10 min)
set -euo pipefail
RG=${1:-rg-insedm-p2-swe}; SYN=0; BENCH=0
for a in "$@"; do [ "$a" = "--synapse" ] && SYN=1; [ "$a" = "--bench" ] && BENCH=1; done
HERE=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$HERE/.." && pwd)
read -r -s -p "MySQL admin password (the Part II one): " PW; echo
if mysql --version 2>/dev/null | grep -qi mariadb; then SSL="--ssl"; else SSL="--ssl-mode=REQUIRED"; fi
LOC=$(az group show -n "$RG" --query location -o tsv)
SRV=$(az mysql flexible-server list -g "$RG" --query "[0].name" -o tsv)
HOST=$(az mysql flexible-server show -g "$RG" -n "$SRV" --query fullyQualifiedDomainName -o tsv)
LAKE=$(az storage account list -g "$RG" --query "[?isHnsEnabled].name | [0]" -o tsv)
ADMIN=$(az mysql flexible-server show -g "$RG" -n "$SRV" --query administratorLogin -o tsv)
echo "   resource group=$RG ($LOC)  mysql=$HOST  lake=$LAKE"
MYSQL="mysql -h $HOST -u $ADMIN -p$PW $SSL"

echo "== 1. Server parameters for the physical design (UTC time zone, event scheduler for the refresh/archive events)"
az mysql flexible-server parameter set -g "$RG" -s "$SRV" -n event_scheduler --value ON -o none
az mysql flexible-server parameter set -g "$RG" -s "$SRV" -n time_zone --value "+00:00" -o none
az mysql flexible-server parameter set -g "$RG" -s "$SRV" -n log_bin_trust_function_creators --value ON -o none
MYIP=$(curl -s https://api.ipify.org)
az mysql flexible-server firewall-rule create -g "$RG" -n "$SRV" -r allow-cloudshell-p3 --start-ip-address "$MYIP" --end-ip-address "$MYIP" -o none || true

echo "== 2. Physical schema + verified data in a new database insurance_p3 (Part II database left unchanged)"
az mysql flexible-server db create -g "$RG" -s "$SRV" -d insurance_p3 -o none
$MYSQL insurance_p3 < "$ROOT/schema/insurance_physical_mysql.sql"
$MYSQL insurance_p3 < "$ROOT/schema/seed_data_p3_mysql.sql"
echo "== 3. Post-load checks (row counts, orphan FKs, lossless joins, summary tables) - expect 160 OK, 0 failed"
$MYSQL insurance_p3 -t < "$ROOT/schema/post_load_checks_p3.sql" | tail -4
echo "== 4. Physical design and model results (screenshot this output)"
$MYSQL insurance_p3 -t < "$HERE/p3_queries_mysql.sql"

echo "== 5. Grow the lake: Parquet zones, model outputs and artifacts, catalog additions"
az storage blob upload-batch --account-name "$LAKE" --auth-mode login -d silver/parquet -s "$ROOT/lake/silver/parquet" --overwrite -o none
az storage blob upload-batch --account-name "$LAKE" --auth-mode login -d gold/parquet -s "$ROOT/lake/gold/parquet" --overwrite -o none
az storage blob upload-batch --account-name "$LAKE" --auth-mode login -d gold/ml -s "$ROOT/lake/gold/ml" --overwrite -o none
az storage blob upload-batch --account-name "$LAKE" --auth-mode login -d gold/models -s "$ROOT/lake/gold/models" --overwrite -o none
az storage blob upload --account-name "$LAKE" --auth-mode login -c catalog -n catalog_p3_additions.json -f "$ROOT/lake/_catalog/catalog_p3_additions.json" --overwrite -o none
az storage fs file list --account-name "$LAKE" --auth-mode login -f silver --path parquet -o table | head -20

if [ "$SYN" = 1 ]; then
  echo "== 6. Azure Synapse workspace (serverless SQL over the lake)"
  az provider register --namespace Microsoft.Synapse --wait
  az provider register --namespace Microsoft.Sql --wait      # Synapse workspace creation fails without it on new subscriptions
  WS="insedm-syn-$(echo "$LAKE" | tail -c 7)"
  az storage fs create --account-name "$LAKE" --auth-mode login -n synapse -o none || true
  az synapse workspace create -g "$RG" -n "$WS" -l "$LOC" --storage-account "$LAKE" --file-system synapse \
     --sql-admin-login-user sqladminuser --sql-admin-login-password "$PW" -o none
  az synapse workspace firewall-rule create -g "$RG" --workspace-name "$WS" -n allow-me --start-ip-address "$MYIP" --end-ip-address "$MYIP" -o none
  MI=$(az synapse workspace show -g "$RG" -n "$WS" --query identity.principalId -o tsv)
  SCOPE=$(az storage account show -n "$LAKE" -g "$RG" --query id -o tsv)
  az role assignment create --assignee "$MI" --role "Storage Blob Data Reader" --scope "$SCOPE" -o none || true
  sed "s/LAKE/$LAKE/g" "$HERE/synapse_serverless.sql" > "$HERE/synapse_serverless_ready.sql"
  echo "   Open https://web.azuresynapse.net -> workspace $WS -> Develop -> SQL script, paste azure3/synapse_serverless_ready.sql, run blocks A-C."
fi

if [ "$BENCH" = 1 ]; then
  echo "== 7. Physical-design benchmark on Azure MySQL (database 'bench')"
  pip install --user -q pymysql scikit-learn pandas 2>/dev/null || true
  az mysql flexible-server db create -g "$RG" -s "$SRV" -d bench -o none || true
  python3 "$ROOT/src/physical/bench3.py" --host "$HOST" --user "$ADMIN" --password "$PW" --runs 9 | tail -32
  $MYSQL -e "DROP DATABASE bench"
fi
echo "== Done. Screenshots: step 3-4 output, the lake's parquet folders (portal), Synapse query results (A-C)."
echo "   Stop the server between uses:  az mysql flexible-server stop -g $RG -n $SRV"
