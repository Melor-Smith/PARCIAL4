# Lote 3: comprobantes emitidos con el plugin y aceptados por SUNAT Beta

Emitidos el 04/12/2026 en este despliegue (base `odoo_docker`, usuario admin, hora de Lima) con
`scripts/evidencia/lote3_sunat_beta.py`, que usa el mismo flujo del botón "Generar y enviar a
SUNAT": el addon arma y firma el XML, el plugin lo corrige y lo vuelve a firmar, y el addon lo
envía a SUNAT Beta (`billService`). La Comunicación de Baja y el Resumen Diario se envían con
`sendSummary` y su CDR llega al consultar el ticket.

Por cada comprobante hay tres archivos del **mismo documento**: el XML firmado, el CDR de SUNAT
(`-CDR.zip`) y el PDF, que muestra "Aceptado por SUNAT" y el mismo hash del XML.

| # | Caso | Documento | CDR de SUNAT Beta | Hash (`DigestValue`) |
|---|---|---|---|---|
| 01 | Factura gravada al contado | `F010-00000001` | 0 "La Factura numero F010-00000001, ha sido aceptada" | `243qQnWXv6MKS26BrCjmIRnfKEjVSGFUltmM+D3duEA=` |
| 02 | Factura exonerada (9997, `VAT`) | `F010-00000002` | 0 "La Factura numero F010-00000002, ha sido aceptada" | `SJ/TRbT7bVBGNMDy1q7bmX4L8AvO7VpbCnPdKwwhJKQ=` |
| 03 | Factura inafecta (9998, `FRE`) | `F010-00000003` | 0 "La Factura numero F010-00000003, ha sido aceptada" | `+jAKEFh1KL5PsdKGNVthaDp5/CTFzrfzVr5FJpSfi70=` |
| 04 | Factura a crédito (cuota a 30 días) | `F010-00000004` | 0 "La Factura numero F010-00000004, ha sido aceptada" | `4rL90mvc+O6aNoUUElTeF2NgXfI9akpJO3Jdtgq+pAw=` |
| 05 | Factura con detracción 037 (12 %, S/ 141,60) a crédito | `F010-00000005` | 0 "La Factura numero F010-00000005, ha sido aceptada" | `BHHKDuRCnXKIZcaWR+kGUOuKIqz5dVr0VHKixu3/0Cs=` |
| 06 | Factura con retención del IGV (3 %, S/ 35,40) a crédito por S/ 1 144,60 | `F010-00000006` | 0 "La Factura numero F010-00000006, ha sido aceptada" | `ODv42vEHxLoLMWk2NyEVUr6MBIeaXkM+ukUWDktbvi0=` |
| 07 | Factura con bonificación gratuita (código 21) | `F010-00000007` | 0 "La Factura numero F010-00000007, ha sido aceptada" | `xsJxBUPPrY5pH0h9SqFy7o10X0l4LIrNIVnECkz9Ot0=` |
| 08 | Boleta a cliente con DNI | `B010-00000001` | 0 "La Boleta numero B010-00000001, ha sido aceptada" | `yRhFEj3Z6ypTDuD8gjXAyGOFfnl3Z3Vxcd9w0pqVR6Q=` |
| 09 | Nota de crédito de F010-00000001 (motivo 01), serie propia | `FC10-00000001` | 0 "La Nota de Credito numero FC10-00000001, ha sido aceptada" | `3Kq3mntQRFW8exMydjftoKiAxLlgyRksFM2+6l0NDTw=` |
| 10 | Nota de débito de F010-00000001 (motivo 01), serie propia | `FD10-00000001` | 0 "La Nota de Debito numero FD10-00000001, ha sido aceptada" | `LGeZ1uLcrulbyjM5SXIrVOm8oM6iUvNX60DgHhtiK3E=` |
| 11 | Comunicación de Baja de F010-00000003 (ticket 1796415700163) | `RA-20261204-1` | 0 "La Comunicacion de baja RA-20261204-1, ha sido aceptada" | `18uowZbcOuYjYwc+JIwuBhA+OPmUku0DlEp/XVazAUg=` |
| 12 | Resumen Diario que anula B010-00000001, estado 3 (ticket 1796415803614) | `RC-20261204-1` | 0 "El Resumen diario RC-20261204-1, ha sido aceptado" | `u0slb8jPy5Kj+oQdrEODCc+wR6FzE6mBR6+kClFHafQ=` |

Verificación de cada archivo (`scripts/validar_comprobante.py` y lectura del CDR):

- los 10 comprobantes: codificación ASCII con cabecera ISO-8859-1, XSD UBL 2.1 y firma XMLDSig
  correctos; el CDR lleva el mismo número y el código 0; el PDF muestra el mismo hash del XML;
- la baja y el resumen: codificación y firma correctas (su esquema es propio de SUNAT) y CDR 0.

**Un rechazo, corregido:** el primer envío del Resumen Diario fue rechazado por SUNAT Beta con el
error **2992** "Error en la linea: 1. Tasa del tributo faltante para código 1000"
(`12-resumen-diario_RC-20261204-1_RECHAZADO-2992.xml`). El OSE-demo de Nubefact había aceptado esa
misma estructura en el lote 2: SUNAT exige en cada línea del resumen la base gravada y la tasa del
IGV (`cbc:TaxableAmount` y `cbc:Percent`). Se corrigió en `tools/resumenes.py`, con su prueba
automática, y el reenvío fue aceptado.

Tras la baja y el resumen aceptados, F010-00000003 y B010-00000001 quedaron "Anulado (baja
aceptada por SUNAT)" y cancelados en Odoo.

## Segunda validación: OSE-demo de Nubefact (criterio A)

Los mismos 12 archivos, sin cambios, se subieron a [probar-xml.nubefact.com](https://probar-xml.nubefact.com)
(opción OSE) el 04/12/2026. Las respuestas están en [`nubefact/`](nubefact/).

| # | Documento | Nubefact | Hash que devuelve Nubefact |
|---|---|---|---|
| 01 | `F010-00000001` | ✅ 0 ACEPTADA | igual al de SUNAT Beta |
| 02 | `F010-00000002` | ✅ 0 ACEPTADA | igual |
| 03 | `F010-00000003` | ✅ 0 ACEPTADA | igual |
| 04 | `F010-00000004` | ✅ 0 ACEPTADA | igual |
| 05 | `F010-00000005` | ✅ 0 ACEPTADA | igual |
| 06 | `F010-00000006` | ❌ **3262** "Si existe retencion de IGV en el comprobante, el receptor debe ser un Agente de Retención" | (no devuelve CDR) |
| 07 | `F010-00000007` | ✅ 0 ACEPTADA | igual |
| 08 | `B010-00000001` | ✅ 0 ACEPTADA | igual |
| 09 | `FC10-00000001` | ✅ 0 ACEPTADA | igual |
| 10 | `FD10-00000001` | ✅ 0 ACEPTADA (captura); el reenvío dio 1033 "registrado previamente" | no visible en la captura |
| 11 | `RA-20261204-1` | ✅ 0 ACEPTADA (captura) | igual (visto en la captura) |
| 12 | `RC-20261204-1` | ✅ 0 ACEPTADA | igual |

**11 de 12 aceptados.** El rechazo del caso 06 no es del XML: SUNAT Beta aceptó ese mismo archivo
y su retención está bien armada (`cac:AllowanceCharge` con el código 62 del Catálogo 53, factor
0.03, S/ 35,40 sobre S/ 1 180,00). El cliente de prueba "AGENTE RETENEDOR DE PRUEBA S.A.C." tiene un
RUC ficticio (20601122333) que **no figura en el padrón de agentes de retención de SUNAT**: Nubefact
consulta ese padrón (regla 3262) y SUNAT Beta no. No se repitió con un RUC real porque el trabajo
usa solo datos de prueba. Queda como evidencia de una regla de negocio que el plugin no puede
comprobar por sí mismo (ver `docs/LIMITACIONES.md`, B8).

Los casos 10 y 11 se respaldan con la captura del primer envío: Nubefact no acepta subir dos veces
el mismo comprobante (1033), así que su respuesta no se pudo copiar después.

Capturas de Odoo (pestaña SUNAT) y de Nubefact de estos mismos documentos: `docs/capturas/parcial4/`.
