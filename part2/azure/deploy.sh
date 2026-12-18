#!/usr/bin/env bash
# Project Part II - deploy the Azure landing zone, upload the data lake, and load the hybrid schema into MySQL.
# Prerequisites: Azure CLI (az), mysql client, an Azure subscription (Azure for Students works).
# Usage:  ./deploy.sh <resource-group> <region>      e.g.  ./deploy.sh rg-insedm-p2 swedencentral
# Azure for Students limits regions by policy; MySQL Flexible Server was available to us in swedencentral (not northcentralus).
set -euo pipefail
RG=${1:-rg-insedm-p2}
LOC=${2:-swedencentral}
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/.." && pwd)

read -r -s -p "MySQL admin password (8+ chars, upper/lower/digit): " PW; echo
MYIP=$(curl -s https://api.ipify.org)
# Azure Cloud Shell ships the MariaDB client, which spells the TLS option differently
if mysql --version 2>/dev/null | grep -qi mariadb; then SSL="--ssl"; else SSL="--ssl-mode=REQUIRED"; fi

echo "== 1. Resource group and infrastructure (Bicep)"
az group create -n "$RG" -l "$LOC" -o none
OUT=$(az deployment group create -g "$RG" -f "$HERE/main.bicep" \
      -p mysqlAdminPassword="$PW" clientIp="$MYIP" --query properties.outputs -o json)
LAKE=$(echo "$OUT" | python3 -c "import sys,json;print(json.load(sys.stdin)['lakeAccount']['value'])")
HOST=$(echo "$OUT" | python3 -c "import sys,json;print(json.load(sys.stdin)['mysqlHost']['value'])")
echo "   lake=$LAKE  mysql=$HOST"

echo "== 2. Give yourself data-plane access to the lake (RBAC, no account keys)"
ME=$(az ad signed-in-user show --query id -o tsv)
SCOPE=$(az storage account show -n "$LAKE" -g "$RG" --query id -o tsv)
az role assignment create --assignee "$ME" --role "Storage Blob Data Contributor" --scope "$SCOPE" -o none || true
sleep 30   # role propagation

echo "== 3. Upload the data lake zones"
for Z in bronze silver gold; do
  az storage blob upload-batch --account-name "$LAKE" --auth-mode login -d "$Z" -s "$ROOT/lake/$Z" --overwrite -o none
done
az storage blob upload-batch --account-name "$LAKE" --auth-mode login -d catalog -s "$ROOT/lake/_catalog" --overwrite -o none
az storage blob list --account-name "$LAKE" --auth-mode login -c gold -o table

echo "== 4. Create the hybrid logical schema and load the verified data"
mysql -h "$HOST" -u edmadmin -p"$PW" $SSL insurance_edm < "$ROOT/schema/insurance_hybrid_mysql.sql"
mysql -h "$HOST" -u edmadmin -p"$PW" $SSL insurance_edm < "$ROOT/schema/seed_data_mysql.sql"
echo "== 5. Post-load checks: row counts per table + orphan foreign keys (all must be OK)"
mysql -h "$HOST" -u edmadmin -p"$PW" $SSL insurance_edm -t < "$ROOT/schema/post_load_checks.sql" | tail -8
mysql -h "$HOST" -u edmadmin -p"$PW" $SSL insurance_edm -t -e \
 "SELECT COUNT(*) AS tables_created FROM information_schema.tables WHERE table_schema='insurance_edm' AND table_type='BASE TABLE';
  SELECT COUNT(*) AS county_measures FROM CountyMeasure; SELECT QuoteID, CountyFIPS, QuotedModalPremium FROM Quote ORDER BY QuotedModalPremium DESC;"

echo "== Done. Screenshot the resource group, the lake containers and the query output for the report."
echo "   Remove everything when finished:  az group delete -n $RG --yes --no-wait"
