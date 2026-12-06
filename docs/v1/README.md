# Versión 1: primer avance del Parcial 4

`Parcial4_v1_Salazar.pdf` es el primer avance del grupo, preparado por **Salazar Ramos, Jhordy
Antonio** (04/12/2026). En su portada figuran los cuatro integrantes. Se conserva sin cambios como
registro de cómo empezó el trabajo.

## Qué logró

- Instalar el addon `l10n_pe_accounting_pro` en el despliegue con Docker del Parcial 3, dar los
  permisos al usuario y cargar un certificado de prueba, con capturas de cada paso.
- Emitir la factura **F001-00000008**, aceptada por SUNAT Beta (CDR 0) y por el OSE-demo de
  Nubefact, con el mismo hash en Odoo y en Nubefact.
- Encontrar la causa del error 2335 de Nubefact (las tildes escritas en UTF-8) con cinco archivos
  de prueba (A a E), y describir qué tablas y campos agrega el addon a la base de datos.

## Por qué se reemplazó

- Corregía las tildes **modificando una línea del código del addon** (`account_move.py`, línea
  112) con el script `scripts/fix_ascii_xml.sh`. Eso va contra la arquitectura plugin y se pierde
  al actualizar el addon; el propio documento lo reconoce en su conclusión.
- Dejaba como limitaciones sin resolver el código `OTH` del Catálogo 05, la venta al crédito, la
  detracción y las bajas.

## Versión final (v2)

La versión final resuelve esas limitaciones con un plugin propio (`addons/l10n_pe_edi_unas`) que
hereda del addon sin modificarlo; el addon queda como submódulo fijo en `terceros/`. El informe
final está en [`docs/informe/`](../informe/README.md) y la evidencia en
[`docs/evidencia-plugin/`](../evidencia-plugin/README.md).

La instalación descrita en esta guía (copiar el addon a `addons/` y correr el script de tildes) ya
no se usa: para instalar, seguir el [README](../../README.md) y [`docs/PARCIAL4_SUNAT.md`](../PARCIAL4_SUNAT.md).
