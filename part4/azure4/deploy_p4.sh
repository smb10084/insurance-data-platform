#!/usr/bin/env bash
# Deploy the Part IV application to Azure (run in Azure Cloud Shell, bash). Re-uses the Part II/III resource group.
#   bash azure4/deploy_p4.sh rg-insedm-p2-swe
# Creates: App Service plan (B1, Linux) + web app (Python 3.12); app settings from Key Vault; runs migrations and seed;
#          nightly schedule: an Azure Data Factory pipeline + trigger that calls POST /ops/run-pipeline/ at 02:15 New York time.
set -euo pipefail
RG="${1:-rg-insedm-p2-swe}"; LOC="swedencentral"
MYSQL=$(az mysql flexible-server list -g "$RG" --query "[0].name" -o tsv)
KV=$(az keyvault list -g "$RG" --query "[0].name" -o tsv)
ADMIN=$(az mysql flexible-server show -g "$RG" -n "$MYSQL" --query administratorLogin -o tsv)
APP="insedm-app-$(echo "$MYSQL" | sed 's/.*-//')"
echo "MySQL $MYSQL, Key Vault $KV, web app $APP"
az mysql flexible-server start -g "$RG" -n "$MYSQL" 2>/dev/null || true
PW=$(az keyvault secret show --vault-name "$KV" -n mysql-admin-password --query value -o tsv)
SECRET=$(python3 -c "import secrets;print(secrets.token_urlsafe(40))")
az keyvault secret set --vault-name "$KV" -n django-secret-key --value "$SECRET" >/dev/null
# shared secret of the nightly scheduler (created once, kept on later deployments)
az keyvault secret show --vault-name "$KV" -n pipeline-token >/dev/null 2>&1 || \
  az keyvault secret set --vault-name "$KV" -n pipeline-token --value "$(python3 -c 'import secrets;print(secrets.token_urlsafe(32))')" >/dev/null
# allow Azure services (App Service) to reach MySQL
az mysql flexible-server firewall-rule create -g "$RG" -n "$MYSQL" --rule-name allow-azure --start-ip-address 0.0.0.0 --end-ip-address 0.0.0.0 >/dev/null
az appservice plan create -g "$RG" -n "${APP}-plan" --is-linux --sku B1 -l "$LOC" >/dev/null
az webapp create -g "$RG" -p "${APP}-plan" -n "$APP" --runtime "PYTHON:3.12" >/dev/null
az webapp identity assign -g "$RG" -n "$APP" >/dev/null
PID=$(az webapp identity show -g "$RG" -n "$APP" --query principalId -o tsv)
az role assignment create --assignee "$PID" --role "Key Vault Secrets User" --scope "$(az keyvault show -n "$KV" --query id -o tsv)" >/dev/null || true
KVURI="https://${KV}.vault.azure.net/secrets"
az webapp config appsettings set -g "$RG" -n "$APP" --settings \
  DB_HOST="${MYSQL}.mysql.database.azure.com" DB_NAME=insurance_p3 DB_USER="$ADMIN" DB_SSL=1 \
  DB_PASSWORD="@Microsoft.KeyVault(SecretUri=${KVURI}/mysql-admin-password/)" \
  DJANGO_SECRET_KEY="@Microsoft.KeyVault(SecretUri=${KVURI}/django-secret-key/)" \
  PIPELINE_TOKEN="@Microsoft.KeyVault(SecretUri=${KVURI}/pipeline-token/)" \
  DJANGO_DEBUG=0 DJANGO_ALLOWED_HOSTS=".azurewebsites.net" DJANGO_CSRF_ORIGINS="https://*.azurewebsites.net" \
  LAKE_ROOT=/home/site/lake SCM_DO_BUILD_DURING_DEPLOYMENT=true \
  WEBSITES_CONTAINER_START_TIME_LIMIT=1200 >/dev/null      # first start loads reference data and trains the text model (> 230 s default)
az webapp config set -g "$RG" -n "$APP" --startup-file "bash startup.sh" >/dev/null
# package: the Django project + the lake folder the pipeline uses
HERE="$(cd "$(dirname "$0")/.." && pwd)"; TMP=$(mktemp -d)
LAKE_SRC="$HERE/lake_seed"; [ -d "$LAKE_SRC" ] || LAKE_SRC="$HERE/../part3/lake"        # deploy kit or repository layout
FIX_SRC="$HERE/fixtures"; [ -d "$FIX_SRC" ] || FIX_SRC="$HERE/tests/fixtures"
cp -r "$HERE/app/." "$TMP/"; cp -r "$LAKE_SRC" "$TMP/lake_seed"; cp -r "$HERE/data_release" "$TMP/data_release"; cp -r "$FIX_SRC" "$TMP/fixtures"
cat > "$TMP/startup.sh" <<'S'
[ -d /home/site/lake ] || cp -r lake_seed /home/site/lake      # persistent lake under /home (survives restarts)
python manage.py migrate --noinput && python manage.py seed_part4 && python manage.py collectstatic --noinput
gunicorn insurance_app.wsgi --bind=0.0.0.0:8000 --timeout 120 --workers 2
S
(cd "$TMP" && zip -qr ../app.zip .)
az webapp config set -g "$RG" -n "$APP" --always-on true >/dev/null
# the remote build (pip install of pandas / scikit-learn) can outlast the HTTP call: deploy asynchronously, then poll
az webapp deploy -g "$RG" -n "$APP" --src-path "$TMP/../app.zip" --type zip --async true >/dev/null || true
for i in $(seq 1 60); do s=$(az webapp log deployment list -n "$APP" -g "$RG" --query "[0].status" -o tsv); [ "$s" = "4" ] && break
  [ "$s" = "3" ] && { echo "build failed: az webapp log deployment show -n $APP -g $RG"; exit 1; }; sleep 20; done
HOST=$(az webapp show -g "$RG" -n "$APP" --query defaultHostName -o tsv)
echo "waiting for the first start (dependencies, migrations, reference data)..."
for i in $(seq 1 40); do code=$(curl -s -o /dev/null -w "%{http_code}" "https://$HOST/login/"); [ "$code" = "200" ] && break; sleep 15; done
echo "HTTP $code  open: https://$HOST   (demo logins on the sign-in page)"

# ---- nightly schedule: Data Factory reads the token from Key Vault (its managed identity), then POSTs to the app
az config set extension.use_dynamic_install=yes_without_prompt >/dev/null 2>&1
ADF=$(az datafactory list -g "$RG" --query "[0].name" -o tsv)
ADF_PID=$(az datafactory show -g "$RG" -n "$ADF" --query identity.principalId -o tsv)
az role assignment create --assignee-object-id "$ADF_PID" --assignee-principal-type ServicePrincipal --role "Key Vault Secrets User" \
  --scope "$(az keyvault show -n "$KV" --query id -o tsv)" >/dev/null 2>&1 || true
cat > "$TMP/nightly.json" <<J
{"description": "Nightly run of the Part IV data-driven pipeline (detect new lake files, validate, re-train, route for approval)",
 "activities": [
  {"name": "GetToken", "type": "WebActivity", "policy": {"timeout": "0.00:01:00", "retry": 2, "secureOutput": true},
   "typeProperties": {"url": "https://${KV}.vault.azure.net/secrets/pipeline-token?api-version=7.4", "method": "GET",
                      "authentication": {"type": "MSI", "resource": "https://vault.azure.net"}}},
  {"name": "RunPipeline", "type": "WebActivity", "dependsOn": [{"activity": "GetToken", "dependencyConditions": ["Succeeded"]}],
   "policy": {"timeout": "0.00:05:00", "retry": 2, "retryIntervalInSeconds": 120, "secureInput": true},
   "typeProperties": {"url": "https://${HOST}/ops/run-pipeline/", "method": "POST", "body": "{}",
                      "headers": {"Content-Type": "application/json", "X-Pipeline-Token": "@activity('GetToken').output.value"}}}]}
J
cat > "$TMP/trigger.json" <<J
{"type": "ScheduleTrigger", "pipelines": [{"pipelineReference": {"referenceName": "nightly_run_pipeline", "type": "PipelineReference"}}],
 "typeProperties": {"recurrence": {"frequency": "Day", "interval": 1, "startTime": "$(date -u -d tomorrow +%Y-%m-%dT00:00:00)",
                    "timeZone": "Eastern Standard Time", "schedule": {"hours": [2], "minutes": [15]}}}}
J
az datafactory trigger stop -g "$RG" --factory-name "$ADF" -n nightly_0215 >/dev/null 2>&1 || true
az datafactory pipeline create -g "$RG" --factory-name "$ADF" -n nightly_run_pipeline --pipeline @"$TMP/nightly.json" >/dev/null
az datafactory trigger create -g "$RG" --factory-name "$ADF" -n nightly_0215 --properties @"$TMP/trigger.json" >/dev/null
az datafactory trigger start -g "$RG" --factory-name "$ADF" -n nightly_0215
echo "schedule: $ADF / nightly_0215 -> $(az datafactory trigger show -g "$RG" --factory-name "$ADF" -n nightly_0215 --query properties.runtimeState -o tsv)"
# smoke test: run the scheduled pipeline once now and show what the app answered
RUN=$(az datafactory pipeline create-run -g "$RG" --factory-name "$ADF" -n nightly_run_pipeline --query runId -o tsv)
for i in $(seq 1 30); do st=$(az datafactory pipeline-run show -g "$RG" --factory-name "$ADF" --run-id "$RUN" --query status -o tsv)
  case "$st" in Succeeded|Failed|Cancelled) break;; esac; sleep 10; done
echo "Data Factory run $RUN: $st"
az datafactory activity-run query-by-pipeline-run -g "$RG" --factory-name "$ADF" --run-id "$RUN" \
  --last-updated-after "$(date -u -d '-1 hour' +%FT%TZ)" --last-updated-before "$(date -u -d '+1 hour' +%FT%TZ)" \
  --query "value[?activityName=='RunPipeline'].{status:status, run:output.run, result:output.status, summary:output.summary}" -o json
echo "stop costs afterwards: az webapp stop -g $RG -n $APP; az mysql flexible-server stop -g $RG -n $MYSQL"
