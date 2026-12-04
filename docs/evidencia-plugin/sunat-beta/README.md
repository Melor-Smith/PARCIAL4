# Factura F009-00000001 aceptada por SUNAT Beta

Emitida desde este despliegue (base `odoo_docker`) y enviada con el botón "Generar y enviar a
SUNAT" el 03/12/2026. Los tres archivos son del **mismo documento**:

| Archivo | Qué es | Dato que los une |
|---|---|---|
| `20600695771-01-F009-00000001.xml` | XML UBL 2.1 firmado, tal como se envió | `DigestValue` = `HpWUezY/FxzIEBSlhBCj3BhIjrcPbzvHVHZ7JrDyink=`, hora 18:16:58 |
| `20600695771-01-F009-00000001-CDR.zip` | Constancia de Recepción de SUNAT Beta (`R-20600695771-01-F009-00000001.xml`) | `ResponseCode` **0**, "La Factura numero F009-00000001, ha sido aceptada", `ReferenceID` F009-00000001, emitida 2026-12-03T18:16:58, respondida 18:17:09 |
| `F009-00000001.pdf` | Representación impresa | Número, fecha, hora 18:16:58 y el mismo hash |

Validación del XML (`scripts/validar_comprobante.py`): codificación ASCII con cabecera ISO-8859-1,
XSD UBL 2.1 válido y firma XMLDSig correcta. En el OSE-demo de Nubefact: ACEPTADA, con
`DocumentHash` igual al `DigestValue` (`docs/VALIDACION.md`).

**Contexto:** esta factura se emitió **antes del plugin**, con la versión v1 del trabajo (el addon
con la línea 112 parchada para escribir el XML en ASCII). El PDF se generó después, con la plantilla
del plugin y sin el teléfono ni el correo de la empresa al pie; el XML y el CDR no cambiaron. La
evidencia de SUNAT Beta de los comprobantes emitidos **con el plugin** es la del lote 3.
