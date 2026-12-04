#!/bin/bash
# Arranque del contenedor de Odoo. Envuelve el entrypoint oficial de la imagen odoo:18.0:
#   1. Configuración efectiva = config/odoo.conf + conexión + contraseña maestra + addons_path.
#   2. Primer arranque: crea la base ODOO_DB y la deja peruana (config/configurar_peru.py).
#   3. Instala los MODULOS de .env que falten (por defecto el plugin SUNAT l10n_pe_edi_unas)
#      y quita los MODULOS_QUITAR (por defecto el autocompletado de empresas).
#   4. Arranca Odoo con el entrypoint oficial, limitado a esa base.
set -euo pipefail

: "${PASSWORD:?Falta POSTGRES_PASSWORD: copie .env.example a .env y ponga sus claves}"
: "${ODOO_MASTER_PASSWORD:?Falta ODOO_MASTER_PASSWORD: copie .env.example a .env y ponga sus claves}"
: "${ODOO_ADMIN_PASSWORD:?Falta ODOO_ADMIN_PASSWORD: copie .env.example a .env y ponga sus claves}"
BASE="${ODOO_DB:-odoo_docker}"

# 0. Claves débiles: Odoo no arranca con las de ejemplo ni con claves cortas. Dejarlas pasar
#    con un aviso no basta: el aviso se pierde en el registro y la clave "cambiar" queda en uso.
exigir_clave_fuerte() {
    local nombre="$1" valor="$2"
    case "${valor,,}" in
        cambiar|odoo|admin|password|contrasena|contraseña|123456|12345678|changeme|secret|postgres)
            echo "[iniciar] ERROR: ${nombre} tiene una clave de ejemplo ('${valor}'). Póngale una propia en .env." >&2
            echo "[iniciar]        Para generar una: openssl rand -base64 18" >&2
            exit 1 ;;
    esac
    if [ "${#valor}" -lt 12 ]; then
        echo "[iniciar] ERROR: ${nombre} tiene menos de 12 caracteres. Genere una con: openssl rand -base64 18" >&2
        exit 1
    fi
}
exigir_clave_fuerte POSTGRES_PASSWORD "$PASSWORD"
exigir_clave_fuerte ODOO_MASTER_PASSWORD "$ODOO_MASTER_PASSWORD"
exigir_clave_fuerte ODOO_ADMIN_PASSWORD "$ODOO_ADMIN_PASSWORD"

# 1. Configuración efectiva. Solo existe dentro del contenedor, legible solo por el usuario odoo.
#    Con ella, "odoo -c /tmp/odoo.conf" funciona también desde "docker compose exec".
umask 077
export ODOO_RC=/tmp/odoo.conf
RUTAS=/mnt/extra-addons
for repo in /mnt/terceros/*/; do
    # Un submódulo sin descargar es una carpeta vacía: Odoo no arranca si la recibe.
    if compgen -G "${repo}*/__manifest__.py" > /dev/null; then
        RUTAS="${RUTAS},${repo%/}"
    else
        echo "[iniciar] Aviso: ${repo} está vacío. Ejecute: git submodule update --init" >&2
    fi
done
cp /etc/odoo/odoo.conf "$ODOO_RC"
cat >> "$ODOO_RC" <<CONF

addons_path = ${RUTAS}
admin_passwd = ${ODOO_MASTER_PASSWORD}
db_host = ${HOST:-db}
db_port = ${PORT:-5432}
db_user = ${USER:-odoo}
db_password = ${PASSWORD}
CONF

export PGPASSWORD="$PASSWORD"
consulta() {
    psql -h "${HOST:-db}" -p "${PORT:-5432}" -U "${USER:-odoo}" -d "$1" -tAXc "$2" 2>/dev/null || true
}
wait-for-psql.py --db_host "${HOST:-db}" --db_port "${PORT:-5432}" --db_user "${USER:-odoo}" \
    --db_password "$PASSWORD" --timeout=60

# 2. Primer arranque: base nueva y localización Perú.
if [ -z "$(consulta postgres "SELECT 1 FROM pg_database WHERE datname = '$BASE'")" ]; then
    echo "[iniciar] Primer arranque: se crea la base '$BASE'."
    odoo -d "$BASE" -i base --stop-after-init --no-http
fi
if [ "$(consulta "$BASE" "SELECT chart_template FROM res_company WHERE id = 1")" != "pe" ]; then
    echo "[iniciar] Configurando la localización Perú (PCGE, PEN, IGV 18 %, es_PE)."
    odoo shell -d "$BASE" --no-http < /config/configurar_peru.py
fi

# 3. Módulos de .env que aún no están instalados (el plugin arrastra a pe_edi_sunat y
#    l10n_pe_accounting_pro por sus dependencias).
FALTAN=()
for modulo in ${MODULOS:-}; do
    if [ "$(consulta "$BASE" "SELECT state FROM ir_module_module WHERE name = '$modulo'")" != "installed" ]; then
        FALTAN+=("$modulo")
    fi
done
if [ ${#FALTAN[@]} -gt 0 ]; then
    LISTA=$(IFS=,; echo "${FALTAN[*]}")
    echo "[iniciar] Instalando: $LISTA"
    odoo -d "$BASE" -i "$LISTA" --stop-after-init --no-http
fi

# Módulos que se quitan (MODULOS_QUITAR de .env). Por defecto partner_autocomplete: se instala
# solo, manda a un servicio externo de Odoo los nombres y RUC que se escriben y reemplazó una
# empresa peruana por "10131431 Canada Inc." (incidencia 17). Se revisa en cada arranque.
QUITAR=()
for modulo in ${MODULOS_QUITAR:-}; do
    if [ "$(consulta "$BASE" "SELECT state FROM ir_module_module WHERE name = '$modulo'")" = "installed" ]; then
        QUITAR+=("'$modulo'")
    fi
done
if [ ${#QUITAR[@]} -gt 0 ]; then
    LISTA=$(IFS=,; echo "${QUITAR[*]}")
    echo "[iniciar] Desinstalando: $LISTA"
    echo "env['ir.module.module'].search([('name', 'in', [$LISTA])]).button_immediate_uninstall(); env.cr.commit()" \
        | odoo shell -d "$BASE" --no-http
fi

# wkhtmltopdf corre dentro del contenedor: con la URL del navegador (localhost:8070) no encuentra
# los estilos y el PDF sale sin formato ni datos del emisor (incidencia 12). Se fija en cada
# arranque, también en bases creadas antes de este cambio.
if [ -n "${ODOO_REPORT_URL:-}" ]; then
    consulta "$BASE" "INSERT INTO ir_config_parameter (key, value, create_uid, write_uid, create_date, write_date)
        VALUES ('report.url', '$ODOO_REPORT_URL', 1, 1, now(), now())
        ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, write_date = now()" > /dev/null
fi
unset PGPASSWORD

# 4. Odoo con el entrypoint oficial (agrega los mismos datos de conexión como argumentos).
exec /entrypoint.sh odoo --database "$BASE" --db-filter "^${BASE}\$" "$@"
