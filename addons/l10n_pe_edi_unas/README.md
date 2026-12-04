# l10n_pe_edi_unas – Plugin SUNAT del equipo

Módulo de Odoo 18 que extiende, **por herencia y sin modificar su código**, los addons de terceros
`pe_edi_sunat` y `l10n_pe_accounting_pro`.

| Archivo | Qué hace |
|---|---|
| `tools/ubl_sunat.py` | Funciones puras sobre el XML: Catálogo 05, forma de pago y cuotas, detracción, gratuitas y bytes en ASCII |
| `tools/resumenes.py` | XML de la Comunicación de Baja (RA) y del Resumen Diario (RC) |
| `models/account_move.py` | Corrige el XML que genera el addon y lo vuelve a firmar; hora de Lima; series de notas; datos del PDF; botón "Anular ante SUNAT" |
| `models/resumen_sunat.py` | Modelo `l10n_pe_edi_unas.resumen`: generar, firmar, enviar (ticket), consultar y anular |
| `models/seguridad.py` | Clave SOL, secreto GRE y certificado solo para el Administrador SUNAT |
| `models/contabilidad_pro.py` | PLE, detracción y percepción con `sudo()`: un facturador puede validar |
| `models/account_journal.py` | Series para notas de crédito y débito |
| `models/guia_remision.py` | Guía de remisión: esquema UBL 2.1, formato GRE 2.0, apellidos y licencia del conductor, ASCII |
| `views/` | Herencia de vistas (factura, diario, ajustes, Contabilidad Pro), bajas y resúmenes, y el PDF |
| `data/` | Grupo SUNAT para el administrador y formato de papel de los comprobantes |
| `tests/` | 23 pruebas automáticas (`bash scripts/probar_plugin.sh`), incluida la prueba de contrato con el addon |
| `data/ir_sequence_data.xml` | Secuencias de Odoo para los identificadores RA y RC |

Dependencias: `pe_edi_sunat`, `l10n_pe_accounting_pro`. Licencia: LGPL-3.
Documentación: [`docs/ARQUITECTURA_PLUGIN.md`](../../docs/ARQUITECTURA_PLUGIN.md),
[`docs/LIMITACIONES.md`](../../docs/LIMITACIONES.md), [`docs/VALIDACION.md`](../../docs/VALIDACION.md).
