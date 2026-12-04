# Limitaciones del addon y qué corrige el plugin

Revisión del addon `pe_edi_sunat` + `l10n_pe_accounting_pro` (commit d9318da) frente a las
reglas de SUNAT. Cada punto se comprobó en el código, en una prueba automática o en Nubefact.

## A. Corregidas por el plugin `l10n_pe_edi_unas`

| # | Limitación del addon | Regla o efecto | Cómo lo corrige el plugin | Evidencia |
|---|---|---|---|---|
| 1 | Escribe el XML en UTF-8 con tildes directas | Nubefact responde **2335** "documento alterado" | Bytes en ASCII (`&#225;`) con cabecera ISO-8859-1. La firma no cambia porque se calcula sobre la forma canónica C14N | F009-00000001 y los 7 casos aceptados del lote 1 |
| 2 | `TaxTypeCode` "OTH" para exonerado, inafecto, exportación e ISC | Catálogo 05 (R.S. 245-2017/SUNAT). Nubefact responde **2377** | `VAT` para 9997, `FRE` para 9995, 9996 y 9998, `EXC` para el ISC | Caso **2b ❌** frente a caso **2 ✅** |
| 3 | La forma de pago siempre sale "Contado"; no hay cuotas | R.S. 193-2020/SUNAT | `Credito`, `Cuota001…` con monto y fecha, tomados del plazo de pago de la factura | Caso 4 ✅, prueba automática |
| 4 | `l10n_pe_accounting_pro` calcula la detracción, pero **no llega al XML** | SPOT: operación 1001, leyenda 2006, medio de pago 001 y cuenta del Banco de la Nación | Conecta los dos módulos: lleva la detracción al XML y al PDF y descuenta su monto del crédito | Caso 5 ✅ |
| 5 | Sin operaciones gratuitas | Catálogo 07 código 21, precio referencial tipo 02, leyenda 1002 | Línea con descuento del 100 % e impuesto "0% Gra": valor referencial en el XML y en el PDF | Caso 9, prueba automática |
| 6 | Sin Comunicación de Baja ni Resumen Diario (`send_summary` existe pero nunca se usa) | Anular una factura (RA) o una boleta (RC, estado 3) | Modelo "Bajas y resúmenes": generar, firmar, enviar, consultar el ticket y cancelar la factura en Odoo | Casos 14 y 15; RA-20261204-1 y RC-20261204-1 aceptados por SUNAT Beta |
| 7 | Las notas usan la serie de la factura: la primera nota de débito sale con el mismo número que la primera factura | Correlativo por serie | Series propias por diario (FC01 o BC01, FD01 o BD01), validadas: misma letra que la serie del diario | Casos 12 y 13, prueba automática |
| 8 | Cualquier usuario interno lee por la API la clave SOL, el secreto GRE, el certificado y su contraseña | Con el .pfx y su clave se firma a nombre de la empresa | `groups=` de Administrador SUNAT; el envío y la firma los leen con `sudo()` tras comprobar el permiso | Prueba automática |
| 9 | Un facturador sin el rol "Contador" de `l10n_pe_accounting_pro` no puede ni abrir una factura (`AccessError`) | Permisos | El PLE, la detracción y la percepción se crean con `sudo()`; la pestaña de Contabilidad Pro solo la ve el Contador | Prueba automática (falla sin el plugin) |
| 10 | El grupo SUNAT no se asigna a nadie: ni el administrador ve el menú | Permisos | Asigna el grupo al administrador al instalar | Incidencia 9 |
| 11 | La hora de emisión sale en UTC si el usuario no tiene zona horaria | Hora adelantada 5 h y a veces con fecha del día siguiente | Hora de Lima por defecto | Prueba automática |
| 12 | El PDF no muestra forma de pago, cuotas, detracción, gratuitas ni importe en letras | Representación impresa | Plantilla heredada y formato de papel propio, para que el texto no se monte sobre la cabecera | `docs/evidencia-plugin/pdf/` |
| 13 | El campo de la clave SOL no tiene etiqueta | Usabilidad: se escribió "MODDATOS moddatos" en un solo campo | Etiqueta y texto de ayuda | — |
| 14 | La guía de remisión no cumple el esquema UBL 2.1 (falta `OrderLineReference`), le falta la hora de emisión y usa la estructura antigua; además tiene el problema de tildes | Nubefact: **0306** y luego **3437** | Completa las líneas, lleva la guía al formato GRE 2.0 (hora, `SUNAT_Envio`, ubigeos, conductor con licencia, placa) y agrega en la guía los campos de apellidos y licencia del conductor | Caso 16: ahora pasa el XSD; ver sección B |
| 15 | El monto neto pendiente no descuenta la **retención del IGV** cuando el cliente es agente de retención | R.S. 193-2020/SUNAT y régimen de retenciones (R.S. 037-2002/SUNAT): 3 % sobre operaciones mayores a S/ 700, salvo si están sujetas a detracción | Usa el dato "Es Agente de Retención" del cliente (de `l10n_pe_accounting_pro`): agrega `cac:AllowanceCharge` con el código 62 (Catálogo 53), tasa 0.03, monto y base, y descuenta la retención de las cuotas. También sale en el PDF | Prueba automática; F010-00000006 aceptada por SUNAT Beta |
| 16 | La numeración RA y RC se calculaba con "máximo + 1": dos envíos simultáneos podían repetir el número | Identificador único `RA/RC-AAAAMMDD-n` | Secuencia de Odoo (`ir.sequence`, sin huecos y con bloqueo de fila) que vuelve a 1 cada día, más un índice único en la base | Prueba automática |
| 17 | No se validaba el plazo de la baja y del resumen | SUNAT los recibe hasta 7 días calendario después de la emisión | Se rechaza antes de enviar, con un mensaje que indica emitir una nota de crédito | Prueba automática |

## B. Pendientes: se documentan, no se corrigen

| # | Limitación | Por qué no se corrige | Qué hacer |
|---|---|---|---|
| 1 | La guía de remisión **no tiene aceptación final** | Corregida, pasa el esquema y las validaciones del OSE, pero Nubefact respondió **5000** "ERROR S:Server": falla del servidor de SUNAT, no del XML. Además, el envío desde Odoo usa la API GRE, que exige credenciales (Client ID y Secret) que no tenemos | Reintentar en Nubefact en otro horario; probar el envío desde Odoo con credenciales GRE reales |
| 2 | La guía usa Inventario (`stock.picking`) sin declararlo | Es del addon; agregar `stock` como dependencia obligaría a instalar Inventario a todos | Instalar Inventario antes de usar guías con albarán (incidencia 15) |
| 3 | Gratuitas solo como **bonificación exonerada** (código 21) | Los retiros gravados (11–16) llevan IGV calculado y no pagado: otro tratamiento contable | Ampliar si la empresa los necesita |
| 4 | Pasar a **producción** | No es código: hacen falta una empresa real, su clave SOL y un certificado de una entidad acreditada | Cambiar el ambiente a "Producción" en Ajustes cuando se tengan |
| 5 | Licencia OPL-1 en el manifiesto y LGPL-3 en el README del addon | La decide el autor | El docente gestionó la autorización del autor para este trabajo; el código del autor se referencia como submódulo, no se copia |
| 6 | **Riesgo de diseño del plugin:** extiende métodos internos del addon (los que empiezan con `_`, como `_l10n_pe_edi_generate_and_sign`) y **firma dos veces**: el addon firma, el plugin quita esa firma, corrige el XML y vuelve a firmar con el mismo certificado | Es la única forma de corregir el XML **sin copiar ni modificar** el código del autor: el addon genera y firma dentro del mismo método. Firmar dos veces cuesta milisegundos y la firma final es la única que queda en el XML | **Prueba de contrato** (`tests/test_contrato_addon.py`): falla si el autor renombra esos métodos, cambia los parámetros de su firmador o la forma de su XML. Antes de actualizar el submódulo `terceros/`, correr `bash scripts/probar_plugin.sh` |
| 7 | La retención no considera si el **emisor** está excluido del régimen (por ejemplo, buen contribuyente) | El addon no tiene ese dato de la empresa | Si la empresa está excluida, desmarcar "Es Agente de Retención" en el cliente |
| 8 | El plugin **no comprueba que el cliente figure en el padrón de agentes de retención**: confía en la casilla "Es Agente de Retención" que se marca a mano | Consultar el padrón exige descargarlo de SUNAT o una API externa, fuera del alcance. Evidencia: Nubefact rechazó F010-00000006 con **3262** porque el cliente de prueba tiene un RUC ficticio; SUNAT Beta, que no consulta el padrón, la aceptó | Marcar la casilla solo si el cliente está en el padrón (consulta RUC de SUNAT). Mejora futura: validarla contra el padrón al guardar el cliente |

## C. No eran fallas (se corrigió el diagnóstico)

| Observación inicial | Lo que se comprobó |
|---|---|
| "Falta el ubigeo en la dirección del emisor" | El addon lo pone si la empresa tiene **distrito**. Era un dato sin llenar |
| "La boleta falla" | El diario no tenía marcado "Usa documentos". Era configuración |
| "Factura con fecha pasada sale a crédito" | Odoo deja el vencimiento en el día de hoy: legalmente es un pago diferido. Usar el plazo "Pago inmediato" |
