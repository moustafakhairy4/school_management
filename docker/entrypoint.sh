#!/bin/bash
# Writes the Odoo config from environment variables, installs the school
# modules into the database on first start, then runs Odoo.
set -euo pipefail

: "${DB_HOST:=db}"
: "${DB_PORT:=5432}"
: "${DB_USER:=odoo}"
: "${DB_PASSWORD:=odoo}"
: "${DB_NAME:=school}"
: "${ADMIN_PASSWORD:=admin}"
: "${LOAD_DEMO:=false}"
: "${SCHOOL_MODULES:=all}"
: "${UPDATE_ON_START:=false}"
: "${OLLAMA_URL:=}"
: "${LIMIT_TIME_REAL:=600}"
: "${RUN_TESTS:=false}"

CONF=/var/lib/odoo/odoo.conf
CUSTOM=/mnt/extra-addons/custom_addons
ENTERPRISE=/mnt/enterprise-addons

# ---- addons path ---------------------------------------------------------
ADDONS="$CUSTOM,/mnt/extra-addons/odoo_apps"
HAS_ENTERPRISE=false
if [ -d "$ENTERPRISE/sale_subscription" ]; then
    ADDONS="$ENTERPRISE,$ADDONS"
    HAS_ENTERPRISE=true
fi

# ---- odoo.conf (generated so no passwords live in the repo) ---------------
cat > "$CONF" <<EOF
[options]
addons_path = $ADDONS
data_dir = /var/lib/odoo
admin_passwd = $ADMIN_PASSWORD
db_host = $DB_HOST
db_port = $DB_PORT
db_user = $DB_USER
db_password = $DB_PASSWORD
db_name = $DB_NAME
dbfilter = ^$DB_NAME\$
list_db = False
proxy_mode = True
limit_time_real = $LIMIT_TIME_REAL
EOF
if [ "$LOAD_DEMO" != "true" ]; then
    echo "without_demo = all" >> "$CONF"
fi
export ODOO_RC="$CONF"

# ---- which modules to install ---------------------------------------------
# Modules that need Odoo Enterprise (sale_subscription).
NEEDS_ENTERPRISE="school_management_admission school_management_admission_ai"

if [ "$SCHOOL_MODULES" = "all" ]; then
    MODULES=""
    for dir in "$CUSTOM"/*/; do
        name=$(basename "$dir")
        [ -f "$dir/__manifest__.py" ] || continue
        if [ "$HAS_ENTERPRISE" = false ] && [[ " $NEEDS_ENTERPRISE " == *" $name "* ]]; then
            echo "[school] Skipping $name: it needs Odoo Enterprise (set ENTERPRISE_ADDONS_PATH)."
            continue
        fi
        MODULES="${MODULES:+$MODULES,}$name"
    done
else
    MODULES="$SCHOOL_MODULES"
fi

# ---- wait for PostgreSQL ----------------------------------------------------
wait-for-psql.py --db_host "$DB_HOST" --db_port "$DB_PORT" \
    --db_user "$DB_USER" --db_password "$DB_PASSWORD" --timeout=60

export PGPASSWORD="$DB_PASSWORD"
module_state() {
    psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" -tAc \
        "SELECT state FROM ir_module_module WHERE name = '$1'" 2>/dev/null || true
}

# ---- test mode: fresh database, install with tests, exit with result ------
if [ "$RUN_TESTS" = "true" ]; then
    # Only the school modules' tests, not Odoo's own thousands.
    TAGS=$(echo "$MODULES" | sed 's/[^,][^,]*/\/&/g')
    echo "[school] TEST RUN on a fresh database '$DB_NAME'"
    echo "[school] Modules: $MODULES"
    dropdb -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" --if-exists "$DB_NAME"
    set +e
    odoo -c "$CONF" -d "$DB_NAME" -i "$MODULES" \
        --test-enable --test-tags "$TAGS" \
        --stop-after-init --no-http --log-level=test
    rc=$?
    set -e
    if [ $rc -eq 0 ]; then
        echo "[school] TESTS PASSED"
    else
        echo "[school] TESTS FAILED (exit code $rc) - search the log for FAIL: / ERROR:"
    fi
    exit $rc
fi

# ---- first start: install, later starts: optional update ------------------
if [ "$(module_state school_management)" != "installed" ]; then
    echo "[school] Installing into database '$DB_NAME': $MODULES"
    odoo -c "$CONF" -d "$DB_NAME" -i "$MODULES" --stop-after-init --no-http
    echo "[school] Install finished."
elif [ "$UPDATE_ON_START" = "true" ]; then
    echo "[school] Updating: $MODULES"
    odoo -c "$CONF" -d "$DB_NAME" -u "$MODULES" --stop-after-init --no-http
fi

# ---- point Admission AI at Ollama -------------------------------------------
if [ -n "$OLLAMA_URL" ] && [ "$(module_state school_management_admission_ai)" = "installed" ]; then
    odoo shell -c "$CONF" -d "$DB_NAME" --no-http --log-level=warn <<PY >/dev/null
env['ir.config_parameter'].sudo().set_param('school_management_admission_ai.ollama_url', '$OLLAMA_URL')
env.cr.commit()
PY
fi

# ---- run Odoo ----------------------------------------------------------------
if [ "${1:-odoo}" = "odoo" ]; then
    shift || true
    exec odoo -c "$CONF" "$@"
fi
exec "$@"
