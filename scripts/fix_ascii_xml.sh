#!/usr/bin/env bash
# Parcial 4: corrige el error 2335 del validador de Nubefact.
# Cambia la linea del addon pe_edi_sunat que serializa el XML firmado:
# antes escribia UTF-8 con tildes directas; ahora escribe ASCII (tildes como
# referencias numericas, ej. &#225;) con declaracion ISO-8859-1.
# La firma no cambia (se calcula sobre el contenido, no sobre como se escribe).
# Uso, desde la raiz del repo:  bash scripts/fix_ascii_xml.sh
set -e
cd "$(dirname "$0")/.."
F=addons/pe_edi_sunat/models/account_move.py
[ -f "$F" ] || { echo "No existe $F. Copia primero el addon (ver docs/PARCIAL4_SUNAT.md)."; exit 1; }
if grep -q "encoding='ascii'" "$F"; then echo "El cambio ya estaba aplicado."; exit 0; fi
cp "$F" "$F.bak"
python3 - "$F" <<'EOF'
import sys
p = sys.argv[1]
s = open(p, encoding='utf-8').read()
old = "signed_bytes = etree.tostring(xml_root, xml_declaration=True, encoding='UTF-8', standalone=False)"
new = "signed_bytes = b\"<?xml version='1.0' encoding='ISO-8859-1' standalone='no'?>\\n\" + etree.tostring(xml_root, encoding='ascii')"
if old not in s:
    sys.exit("No se encontro la linea original (otra version del addon?). No se cambio nada.")
open(p, 'w', encoding='utf-8').write(s.replace(old, new))
print("Listo. Respaldo en " + p + ".bak")
EOF
grep -n "signed_bytes = " "$F"
echo "Ahora reinicia Odoo:  docker compose restart odoo"
