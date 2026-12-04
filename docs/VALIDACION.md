# Validación de los comprobantes

Cada XML se revisa con cuatro criterios. El principal es el **A**: lo pidió el docente.

| | Criterio | Herramienta | Qué demuestra |
|---|---|---|---|
| **A** | OSE | [probar-xml.nubefact.com](https://probar-xml.nubefact.com), opción OSE, "Firmar" sin marcar | Que cumple las reglas de validación de SUNAT, aplicadas por un OSE autorizado |
| **B** | Esquema | `scripts/validar_comprobante.py` (XSD UBL 2.1 de OASIS) | Que la estructura del XML es correcta |
| **C** | Firma | `scripts/validar_comprobante.py` | Que la firma XMLDSig es válida y que el XML no cambió después de firmarlo |
| — | SUNAT Beta | Botón "Generar y enviar a SUNAT" de Odoo | Que SUNAT lo recibe y devuelve un CDR |

**Hash:** el `DocumentHash` que devuelve el OSE debe ser **idéntico** al *DigestValue* que muestra
Odoo. Si coincide, llegó exactamente el XML que firmó Odoo, sin un solo byte cambiado.

Cómo validar B y C con un XML descargado de Odoo:

```bash
docker compose exec -T odoo python3 /mnt/scripts/validar_comprobante.py - < factura.xml
```

## Lote 3: emitidos con el plugin y aceptados por SUNAT Beta (evidencia definitiva)

Los 12 documentos del lote 3 se emitieron en Odoo con el plugin, se enviaron a **SUNAT Beta** y
recibieron su **CDR con código 0**: facturas gravada, exonerada, inafecta, a crédito, con
detracción, con retención y con bonificación gratuita; boleta; nota de crédito; nota de débito;
Comunicación de Baja y Resumen Diario. Por cada comprobante están el XML, el CDR y el PDF del mismo
documento, con el mismo hash. Tabla completa, hashes y el rechazo 2992 del primer Resumen Diario
(corregido): [`docs/evidencia-plugin/sunat-beta/lote3/`](evidencia-plugin/sunat-beta/lote3/README.md).

| Criterio | Resultado del lote 3 |
|---|---|
| SUNAT Beta (CDR) | 12 de 12 aceptados (código 0); el Resumen Diario, en el segundo envío |
| B XSD UBL 2.1 | 10 de 10 comprobantes válidos (la baja y el resumen no tienen XSD de OASIS) |
| C Firma XMLDSig | 12 de 12 válidas |
| PDF coherente | 10 de 10 con "Aceptado por SUNAT" y el mismo hash del XML |
| A Nubefact | 11 de 12 aceptados. F010-00000006 rechazado con **3262**: el cliente de prueba tiene un RUC ficticio que no está en el padrón de agentes de retención (SUNAT Beta sí lo aceptó). Respuestas en `lote3/nubefact/`, capturas en `docs/capturas/parcial4/` |

## Primera factura enviada a SUNAT Beta (v1, antes del plugin)

| Comprobante | SUNAT Beta (CDR) | A Nubefact | B XSD | C Firma | Hash (Odoo = Nubefact) |
|---|---|---|---|---|---|
| F009-00000001, gravada al contado, S/ 330,40 | ✅ 0 "ha sido aceptada" | ✅ 0 ACEPTADA | ✅ | ✅ | `HpWUezY/FxzIEBSlhBCj3BhIjrcPbzvHVHZ7JrDyink=` |

El XML firmado, el **CDR de SUNAT Beta** y el PDF de este mismo documento están en
`docs/evidencia-plugin/sunat-beta/`.

## Lote 1: casos del plugin (serie F099/B099), 03/12/2026

| # | Caso | Lo que se prueba | B | C | **A Nubefact** |
|---|---|---|---|---|---|
| 1 | Factura gravada al contado | Flujo básico, tildes en ASCII | ✅ | ✅ | ✅ 0 |
| **2b** | Factura exonerada **sin el plugin** (`TaxTypeCode` OTH, como el addon) | Falla del addon | ✅ | ✅ | ❌ **2377** "El Name o TaxTypeCode debe corresponder al código de tributo" |
| **2** | La **misma** factura exonerada **con el plugin** (`VAT`) | Corrección del Catálogo 05 | ✅ | ✅ | ✅ 0 |
| 3 | Factura inafecta (`FRE`) | Catálogo 05 | ✅ | ✅ | ✅ 0 |
| 4 | Factura a crédito en 2 cuotas | Forma de pago (R.S. 193-2020) | ✅ | ✅ | ✅ 0 |
| 5 | Detracción 037 (12 %, S/ 141.60) a crédito | Operación 1001, leyenda 2006, cuenta del Banco de la Nación, monto neto pendiente | ✅ | ✅ | ✅ 0 |
| 6 | Boleta a cliente con DNI | Tipo 03, documento de identidad 1 | ✅ | ✅ | ✅ 0 |
| 7 | Nota de crédito que anula la factura 1 | Tipo 07, motivo 01 | ✅ | ✅ | ✅ 0 |

En los 7 aceptados el hash del OSE coincide con el de Odoo. **Los casos 2b y 2 son la prueba de
que el plugin corrige una falla real del addon**: es la misma factura y solo cambia el
`TaxTypeCode`. El valor correcto lo fija el Catálogo 05 de SUNAT (anexo de la
R.S. 245-2017/SUNAT): exonerado (9997) con `VAT`, inafecto (9998) y exportación (9995) con `FRE`.

Archivos: `docs/evidencia-plugin/xml-prevalidacion/`. Nota: estos XML salieron con hora UTC
(03:51), porque se generaron por consola sin zona horaria. El plugin ahora usa la hora de Lima
por defecto (incidencia 24).

## Lote 2: funciones nuevas del plugin (serie F098/B098), 04/12/2026

| # | Caso | Lo que se prueba | B | C | **A Nubefact** | Hash (plugin = Nubefact) |
|---|---|---|---|---|---|---|
| 8 | Factura base F098-00000001 | Referencia para las notas; hora de Lima (23:54:37) | ✅ | ✅ | ✅ 0 | `y6HdFpvXsFTZfd/f5VlrYIrfeb1yz/KeKduZO5rMxUs=` |
| 9 | Factura con bonificación gratuita | Catálogo 07 código 21, precio referencial (tipo 02), leyenda 1002 | ✅ | ✅ | ✅ 0 | `XUIEHOyoBmfMVoZ53xKqxlyDbFcBrlpy13APY5oL16k=` |
| 10 | Detracción **en dólares** a crédito | Detracción en soles (S/ 531.00) sobre una factura en USD | ✅ | ✅ | ✅ 0 | `IyzcdkGQAu/fwpeb8PG52017RPKuIFmyukGZ0LABM2U=` |
| 11 | Boleta B098-00000001 | Cliente con DNI | ✅ | ✅ | ✅ 0 | `NPdHQtUvx4V6PLY3qCOPuNZl40aXTrZWpYL8+7pYAyY=` |
| 12 | Nota de crédito **FC98**-00000001 | Serie propia para notas de crédito | ✅ | ✅ | ✅ 0 | `4QBlhMiCmjuZ0Kv81ieUY/hpxpgZNzhM+Q48hd+AUiI=` |
| 13 | Nota de débito **FD98**-00000001 | Tipo 08 y serie propia | ✅ | ✅ | ✅ 0 | `Kf6EJNv5SjIHEIHGcy0XlwcLBF2oL0L+gecSB6AgXsc=` |
| 14 | Comunicación de Baja RA-20261203-1 (anula la factura 9) | VoidedDocuments | N/A | ✅ | ✅ 0 | `+sU1CRZEY5rco+n7z7c4vRWb0Oxu1e/iWZ8KGOtEKVc=` |
| 15 | Resumen Diario RC-20261203-1 (anula la boleta 11, estado 3) | SummaryDocuments | N/A | ✅ | ✅ 0 | `P7paO+mIiwUFEZTR5nNk2frqS410ihGh9RncrKywML0=` |
| 16 | Guía de remisión T098-00000001 | DespatchAdvice, formato GRE 2.0 | ✅ | ✅ | ⚠️ 5000 (ver abajo) | — |

N/A: el esquema de la baja y del resumen es propio de SUNAT y no está en `scripts/xsd/`; lo
valida el OSE. Los casos 14 y 15 se enviaron después de sus comprobantes (9 y 11).

**Los 8 primeros casos fueron aceptados con un hash idéntico al de Odoo.** Ninguna de esas
funciones existía en el addon: gratuitas, detracción, series de notas, nota de débito, baja y
resumen diario.

### La guía de remisión, paso a paso

El propio autor del addon advierte en el código que la guía es "una reconstrucción" que no pudo
probar contra SUNAT. Lo que respondió Nubefact en cada intento:

| Intento | Respuesta | Causa | Corrección en el plugin |
|---|---|---|---|
| 1 | ❌ **0306** "No se puede leer (parsear) el archivo XML": se esperaba `OrderLineReference` y llegó `Item` | No cumple el esquema UBL 2.1 | `completar_lineas_guia`: agrega `cac:OrderLineReference/cbc:LineID` a cada línea |
| 2 | ❌ **3437** "No existe información en el campo de hora de emisión" | Falta `cbc:IssueTime`, que exige la GRE 2.0 | `ajustar_guia_gre_2_0`: hora de Lima, `SUNAT_Envio`, ubigeos con catálogo INEI, apellidos, cargo y licencia del conductor, placa en `TransportEquipment` |
| 3 y 4 | ⚠️ **5000** "La Sunat no entregó código, ERROR S:Server" (dos veces, en dos navegadores) | Falla del servidor de SUNAT al responder (`S:Server` es el error genérico de servidor en SOAP) | — |

El 5000 ya no es una observación sobre el XML: el documento pasó el esquema y las validaciones
que antes fallaban, y el OSE lo derivó a SUNAT. La constancia final no se obtuvo por una falla
del servicio de guías de SUNAT. Por eso la guía queda **validada en esquema y firma, pero sin
aceptación final** (`docs/LIMITACIONES.md`, sección B).

Archivos: `docs/evidencia-plugin/xml-lote2/` (la guía es la versión corregida) y los PDF en
`docs/evidencia-plugin/pdf/`.

## Pruebas automáticas del plugin

```bash
bash scripts/probar_plugin.sh      # crea una base temporal, prueba y la borra (4 a 8 min)
```

Resultado: **23 pruebas, 0 fallas**. Las de comprobantes firman con un certificado generado en la
prueba y verifican la firma de forma independiente:

| Prueba | Qué comprueba |
|---|---|
| `test_ubl_sunat` (7 pruebas) | Catálogo 05, contado, crédito, detracción, `OrderLineReference` de la guía, ASCII sin cambiar la forma canónica, firma retirada |
| `test_xml_ascii_y_firma_valida` | XML solo ASCII, firma válida, hash y QR consistentes |
| `test_catalogo_05_exonerado_e_inafecto` | `VAT` para 9997 y `FRE` para 9998 |
| `test_credito_en_cuotas` | `Credito`, `Cuota001`, `Cuota002`, montos y fechas |
| `test_detraccion_a_credito` | 1001, 2006, 037, 12 %, monto neto; error claro si falta la cuenta del Banco de la Nación |
| `test_operacion_gratuita` | Valor referencial, tipo de precio 02, código 21, leyenda 1002, total sin la bonificación |
| `test_series_propias_para_notas` | NC en FC01, ND en FD01; las facturas siguen su propio correlativo |
| `test_comunicacion_de_baja_y_resumen_diario` | RA con `DocumentSerialID` y número; RC con estado 3, total, IGV y DNI |
| `test_hora_de_lima_si_el_usuario_no_tiene_zona` | Hora de emisión en hora de Lima |
| `test_facturador_sin_rol_de_contador` | Un facturador puede abrir, validar y emitir (sin el plugin: `AccessError`) |
| `test_secretos_solo_para_administrador_sunat` | La clave SOL y el certificado no se leen por la API, pero se puede emitir |
| `test_retencion_del_igv` | Cliente agente de retención: `AllowanceCharge` 62, 0.03, S/ 35.40 sobre S/ 1 180.00 y crédito por S/ 1 144.60; sin retención por debajo de S/ 700 |
| `test_bajas_sin_numeros_repetidos_y_con_plazo` | Dos bajas del mismo día: `RA-…-1` y `RA-…-2`; una baja de 8 días se rechaza ("Fuera de plazo") |
| `test_contrato_addon` (4 pruebas) | Los métodos, campos y funciones del addon que el plugin extiende siguen existiendo con los mismos parámetros, y el XML original del addon tiene la forma que el plugin corrige |

## Integración continua

`.github/workflows/pruebas.yml` corre estas pruebas en GitHub Actions en cada push y en cada pull
request: levanta el mismo despliegue del README con claves generadas al vuelo y ejecuta
`scripts/probar_plugin.sh`. Si una prueba falla, el commit queda marcado en rojo en GitHub. Para
verificar que las pruebas detectan errores, basta cambiar un valor del Catálogo 05 en
`tools/ubl_sunat.py` (por ejemplo `'9997': ('EXO', 'OTH')`): `test_catalogo_05` y
`test_catalogo_05_exonerado_e_inafecto` fallan.
