# Capturas del Parcial 4 (lote 3)

Tomadas el 04/12/2026 por el integrante que hizo la validación, en su propio despliegue
(Odoo 18 en Docker, base `odoo_docker`) y en [probar-xml.nubefact.com](https://probar-xml.nubefact.com).
Corresponden a los documentos de [`docs/evidencia-plugin/sunat-beta/lote3/`](../../evidencia-plugin/sunat-beta/lote3/README.md).

## Nubefact (OSE-demo): respuesta a cada XML del lote 3

| Archivo | Documento | Resultado |
|---|---|---|
| `nubefact-01-F010-00000001-aceptada.png` | F010-00000001, gravada al contado | 0 ACEPTADA |
| `nubefact-02-F010-00000002-aceptada.png` | F010-00000002, exonerada | 0 ACEPTADA |
| `nubefact-03-F010-00000003-aceptada.png` | F010-00000003, inafecta | 0 ACEPTADA |
| `nubefact-04-F010-00000004-aceptada.png` | F010-00000004, crédito | 0 ACEPTADA |
| `nubefact-05-F010-00000005-aceptada.png` | F010-00000005, detracción | 0 ACEPTADA |
| `nubefact-06-F010-00000006-rechazada-3262.png` | F010-00000006, retención | **3262**: el receptor (RUC de prueba) no está en el padrón de agentes de retención |
| `nubefact-07-F010-00000007-aceptada.png` | F010-00000007, gratuita | 0 ACEPTADA |
| `nubefact-08-B010-00000001-aceptada.png` | B010-00000001, boleta | 0 ACEPTADA |
| `nubefact-09-FC10-00000001-aceptada.png` | FC10-00000001, nota de crédito | 0 ACEPTADA |
| `nubefact-10-FD10-00000001-aceptada.png` | FD10-00000001, nota de débito | 0 ACEPTADA |
| `nubefact-11-RA-20261204-1-aceptada.png` | RA-20261204-1, comunicación de baja | 0 ACEPTADA |
| `nubefact-12-RC-20261204-1-aceptada.png` | RC-20261204-1, resumen diario | 0 ACEPTADA |

## Odoo

| Archivo | Qué muestra |
|---|---|
| `odoo-01-lista-lote3.png` | Facturas del lote 3; F010-00000003 y B010-00000001 canceladas tras la baja y el resumen |
| `odoo-02-F010-00000006-sunat.png` | Pestaña SUNAT de F010-00000006: aceptada, hash y CDR 0 |
| `odoo-03-F010-00000006-impreso.pdf` | PDF impreso desde Odoo de F010-00000006 |
| `odoo-03a-F010-00000006-pdf-pagina1.png` | Página 1 del PDF: estado SUNAT, hash, QR y totales |
| `odoo-03b-F010-00000006-pdf-retencion.png` | Página 2 del PDF: retención del IGV S/ 35,40, neto S/ 1 144,60 y cuota |
| `odoo-04-bajas-y-resumenes.png` | RA-20261204-1 y RC-20261204-1 aceptados por SUNAT, con su ticket |
| `odoo-05-F010-00000003-anulada.png` | F010-00000003 "Anulado (baja aceptada por SUNAT)" con RA-20261204-1 |
| `odoo-06-detracciones-lista.png` | Detracción de F010-00000005 registrada por el addon (Contabilidad Perú) |
| `odoo-07-detraccion-F010-00000005.png` | Detalle: 12 %, S/ 141,60 a depositar y S/ 1 038,40 de neto al proveedor |

Las imágenes `odoo-03a` y `odoo-03b` son las páginas del PDF impreso convertidas a imagen.
