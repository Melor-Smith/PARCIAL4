# Incidencias y soluciones

Bitácora de los problemas reales que aparecieron, con su causa y su solución. **Estado**:
✅ ya no ocurre (se resolvió en el proyecto), 📘 se evita siguiendo la guía, ℹ️ informativa o
inofensiva.

| # | Problema | Causa | Solución | Estado |
|---|---|---|---|---|
| 1 | Al imprimir una cotización sale HTML y el aviso "Unable to find Wkhtmltopdf" (modo B, WSL) | Ubuntu 26.04 no trae `wkhtmltopdf` | Instalar el `.deb` de jammy (0.12.6.1-3) de github.com/wkhtmltopdf/packaging | 📘 |
| 2 | Tras instalar wkhtmltopdf seguía el aviso (modo B) | Odoo detecta el programa solo al arrancar | Reiniciar Odoo | 📘 |
| 3 | La base de datos debe ser UTF8 | Requisito de Odoo | Docker crea PostgreSQL con `--encoding=UTF8` | ✅ |
| 4 | "Oh snap!": no se puede cambiar la moneda de la empresa | Ya hay apuntes contables | `configurar_peru.py` fija Perú y PEN **antes** de instalar Contabilidad | ✅ |
| 5 | RUC rechazado | Odoo valida el dígito verificador: es lo correcto | Usar un RUC válido (ej. 20123456786) | ℹ️ |
| 6 | `psycopg2.InterfaceError` al detener con Ctrl+C (modo B) | Hilos cron al cerrar con Python 3.14 | Inofensivo, o usar Python 3.12 | ℹ️ |
| 7 | Impuesto "15 %" en la base de WSL | Datos de demostración genéricos | La base Docker usa IGV 18 % (Perú) | ℹ️ |
| 8 | Docker Desktop no muestra el puerto en la fila del proyecto | Los puertos son de cada contenedor | Ver el contenedor `odoo-1` | ℹ️ |
| 9 | No aparece el menú "Facturación Electrónica SUNAT" | El addon no asigna su grupo a nadie | El plugin asigna el grupo al administrador | ✅ |
| 10 | Nubefact: error 2335 "documento alterado" | El addon escribe las tildes en UTF-8 | El plugin escribe el XML en ASCII (antes se parchaba la línea 112 del addon con `scripts/fix_ascii_xml.sh`) | ✅ |
| 11 | Nubefact: error 1033 | El OSE-demo ya tenía ese número registrado para ese RUC con otros datos | Usar una serie nueva (por eso F009, F099, F098) | 📘 |
| 12 | El PDF sale sin estilos ni datos del emisor | wkhtmltopdf corre dentro del contenedor y busca los estilos en `localhost:8070`, que adentro no existe | `report.url = http://localhost:8069`: `iniciar.sh` lo fija en cada arranque | ✅ |
| 13 | `$'\r': command not found` al ejecutar un `.sh` clonado en Windows | Git en Windows convierte los saltos de línea a CRLF | `.gitattributes` fuerza LF | ✅ |
| 14 | El addon no aparece en Aplicaciones, sin ningún error | Se clonó sin `--recurse-submodules` y `terceros/` está vacía | `git submodule update --init`; `iniciar.sh` avisa en el registro | 📘 |
| 15 | `Field pe.edi.despatch.picking_id with unknown comodel_name 'stock.picking'` en el registro | El addon usa Inventario para las guías sin declararlo | Inofensivo; instalar Inventario antes de usar guías con albarán | ℹ️ |
| 16 | `<string>:38: (ERROR/3) Unexpected indentation.` en el registro | Error de formato en la descripción de un módulo del addon | Inofensivo | ℹ️ |
| 17 | La empresa pasó a llamarse **"10131431 Canada Inc."**, con dirección en Montréal y moneda CAD | El módulo `partner_autocomplete` buscó el texto en un servicio externo de Odoo y rellenó con una empresa real | Corregir a mano; `iniciar.sh` desinstala `partner_autocomplete` en cada arranque (`MODULOS_QUITAR`) | ✅ |
| 18 | Al desinstalar `partner_autocomplete`, el registro muestra `violates foreign key constraint "iap_account_service_id_fkey"` | Odoo no puede borrar un dato de su servicio IAP que otra tabla aún usa | Inofensivo: el módulo queda desinstalado | ℹ️ |
| 19 | Se creó una empresa duplicada | Se pulsó "Nuevo" en Empresas en vez de editar la existente | Archivarla | 📘 |
| 20 | Se escribió "MODDATOS moddatos" en un solo campo | El campo de la clave SOL no tenía etiqueta | El plugin le pone etiqueta | ✅ |
| 21 | No abre `http://localhost:8070` con el puerto solo en 127.0.0.1 | Windows prueba primero la dirección IPv6 `::1` | El compose publica también `[::1]` | ✅ |
| 22 | Nubefact: error **2377** en una factura exonerada | El addon usa `OTH` y SUNAT pide `VAT` (Catálogo 05) | El plugin corrige el Catálogo 05 | ✅ |
| 23 | Un facturador no puede abrir ni validar facturas (`AccessError`) | `l10n_pe_accounting_pro` crea el PLE y la detracción con los permisos del usuario | El plugin los crea con `sudo()` | ✅ |
| 24 | XML con hora 03:51 cuando en Lima eran las 22:51 | Se generó sin zona horaria (consola) y el addon usa la del usuario | El plugin usa la hora de Lima por defecto | ✅ |
| 25 | Una factura con fecha pasada sale como **Crédito** | Odoo deja el vencimiento en el día de hoy: es un pago diferido | Plazo "Pago inmediato" o vencimiento igual a la fecha de emisión | 📘 |
| 26 | "La cuenta bancaria de su empresa no es de confianza" al validar | Odoo 18 exige que un administrador apruebe las cuentas de la empresa | Aprobar la cuenta del Banco de la Nación en Contactos > Cuentas bancarias | 📘 |
| 27 | En PDF de dos páginas, el texto se monta sobre el RUC de la cabecera | La cabecera (logo, dirección y RUC) mide unos 65 mm y el A4 de Odoo deja 52 mm | El plugin usa el formato de papel "A4 - Comprobantes SUNAT" (72 mm) | ✅ |
| 28 | Las pruebas fallan con "Port 8069 is in use" | Odoo revisa el puerto aunque no lo use | `--http-port 8099` en `scripts/probar_plugin.sh` | ✅ |
| 29 | `Invalid language code: es_PE` en la base del Parcial 3 | Esa base se creó desde el navegador con español de Ecuador (`es_EC`) | Las bases nuevas se crean con `es_PE` (`configurar_peru.py`) | ℹ️ |
| 30 | Nubefact: **0306** "No se puede leer (parsear) el archivo XML" en la guía de remisión | El addon no pone `cac:OrderLineReference` en las líneas: no cumple el esquema UBL 2.1. Nuestro validador no tenía el XSD de la guía | El plugin completa las líneas; `scripts/xsd/` ahora incluye `UBL-DespatchAdvice-2.1.xsd` | ✅ |
| 31 | Nubefact: **3437** "No existe información en el campo de hora de emisión" en la guía | El addon arma la guía con la estructura antigua, sin `cbc:IssueTime` | El plugin la lleva al formato GRE 2.0 | ✅ |
| 32 | Nubefact: **5000** "La Sunat no entregó código, ERROR S:Server" en la guía | Falla del servidor de SUNAT al responder; se repitió en dos intentos y en dos navegadores | Reintentar más tarde; no depende del XML | ℹ️ |
| 33 | Al copiar un XML desde el navegador sale con saltos de línea y tildes directas | Edge muestra el XML reformateado | Arrastrar el **archivo** a Nubefact, nunca copiar su texto: reformatear rompe la firma (2335) | 📘 |
