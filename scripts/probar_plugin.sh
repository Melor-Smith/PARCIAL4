#!/bin/bash
# Pruebas automáticas del plugin l10n_pe_edi_unas, en una base temporal que se crea y se borra:
# la base de trabajo no se toca. Tarda de 4 a 8 minutos (instala Odoo + localización Perú).
#   bash scripts/probar_plugin.sh
set -euo pipefail
cd "$(dirname "$0")/.."
BASE=prueba_plugin_unas

docker compose exec -T odoo bash -c "
    export PGPASSWORD=\"\$PASSWORD\" LC_ALL=C.UTF-8
    dropdb -h \"\$HOST\" -U \"\$USER\" --if-exists $BASE 2>/dev/null
    # Otro puerto: el 8069 lo ocupa el Odoo que ya está corriendo en el contenedor.
    odoo -c /tmp/odoo.conf -d $BASE -i l10n_pe_edi_unas --test-enable --test-tags /l10n_pe_edi_unas \
         --stop-after-init --http-port 8099 --log-level=test 2>&1 \
        | grep -E 'l10n_pe_edi_unas|ERROR|FAIL|Traceback|tests'
    estado=\${PIPESTATUS[0]}
    dropdb -h \"\$HOST\" -U \"\$USER\" --if-exists $BASE 2>/dev/null
    exit \$estado
"
