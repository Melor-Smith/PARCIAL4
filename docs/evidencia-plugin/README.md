# Evidencia: los plugins cambian la base de datos sin tocar el núcleo

## 1. Addon de terceros: `pe_edi_sunat` + `l10n_pe_accounting_pro`

Medido antes y después de instalarlos desde *Aplicaciones* en una base Odoo 18 con localización
Perú (PostgreSQL 16, commit del addon d9318da, 02/12/2026):

| | Antes | Después | Diferencia |
|---|---:|---:|---:|
| Tablas | 400 | 429 | **+29** |
| Columnas | 4 079 | 4 507 | **+428** |

Archivos: `tablas-antes.txt`, `tablas-despues.txt`, `tablas-nuevas.txt`, `columnas-antes.txt`,
`columnas-despues.txt` y `columnas-nuevas.txt`. Consultas:

```sql
SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY 1;
SELECT table_name || '.' || column_name FROM information_schema.columns
WHERE table_schema = 'public' ORDER BY 1;
```

**Tablas nuevas (modelos propios, `_name`):**

| Módulo | Tablas | Para qué |
|---|---|---|
| `pe_edi_sunat` | `pe_edi_certificate`, `pe_edi_log`, `pe_edi_despatch`, `pe_edi_despatch_line` | Certificado digital, bitácora de envíos, guías de remisión |
| `l10n_pe_accounting_pro` | 23 tablas `l10n_pe_accounting_*` y 2 de relación | PLE, detracciones, retenciones, percepciones, activos fijos, PLAME, estados financieros |

**Columnas nuevas en tablas del núcleo (herencia, `_inherit`):**

| Tabla del núcleo | Columnas nuevas | Ejemplos |
|---|---:|---|
| `res_company` (empresa) | 23 | `l10n_pe_edi_environment`, `l10n_pe_edi_sol_user`, `l10n_pe_edi_certificate_id`, `l10n_pe_detraction_bank_account_id` |
| `account_move` (factura) | 12 | `l10n_pe_edi_state`, `l10n_pe_edi_cdr_code`, `l10n_pe_edi_hash`, `l10n_pe_edi_qr_data` |
| `res_partner` (cliente) | 3 | |
| `product_template` (producto) | 1 | `l10n_pe_detraction_category_id` |
| `account_journal` (diario) | 1 | `l10n_pe_edi_series` (F001, B001) |

El XML firmado, el CDR y el QR **no** son columnas: se declaran con `attachment=True` y Odoo los
guarda en `ir_attachment` y en el disco (`/var/lib/odoo/filestore`).

## 2. Plugin del equipo: `l10n_pe_edi_unas`

Medido en la base `odoo_docker` el 03/12/2026, con el plugin instalado:

| Cambio | Cantidad | Detalle |
|---|---:|---|
| Tablas nuevas | **2** | `l10n_pe_edi_unas_resumen` (Comunicación de Baja y Resumen Diario) y su relación con las facturas `account_move_l10n_pe_edi_unas_resumen_rel` |
| Columnas nuevas en tablas existentes | **5** | `account_move.l10n_pe_edi_forma_pago`, `account_journal.l10n_pe_edi_series_nc`, `account_journal.l10n_pe_edi_series_nd`, `pe_edi_despatch.l10n_pe_unas_conductor_apellidos`, `pe_edi_despatch.l10n_pe_unas_conductor_licencia` (estas dos en una tabla del **addon**: un plugin también extiende a otro plugin) |
| Valor nuevo en una columna existente | 1 | `account_move.l10n_pe_edi_state` = `cancelled` (`selection_add`) |
| Vistas heredadas o nuevas | **8** | 6 heredan vistas del addon o de Odoo (factura, diario, ajustes, guía de remisión, pestaña de Contabilidad Pro y el PDF); 2 son propias (lista y formulario de bajas) |
| Campos restringidos | 4 | Clave SOL, secreto GRE, contraseña y archivo del certificado: solo el Administrador de Facturación Electrónica |
| Otros registros | 8 | 1 menú, 1 acción, 2 reglas de acceso, 1 formato de papel, 2 secuencias (RA y RC), el grupo SUNAT para el administrador; además un índice único que impide repetir un identificador RA o RC |

Consultas usadas:

```sql
-- Qué registró el plugin en la base
SELECT model, count(*) FROM ir_model_data WHERE module = 'l10n_pe_edi_unas' GROUP BY model;
-- Qué vistas hereda y de cuál
SELECT v.name, p.name AS hereda_de FROM ir_ui_view v
JOIN ir_model_data d ON d.model = 'ir.ui.view' AND d.res_id = v.id AND d.module = 'l10n_pe_edi_unas'
LEFT JOIN ir_ui_view p ON p.id = v.inherit_id;
```

Al **desinstalar** el plugin, Odoo borra sus 2 tablas, sus 5 columnas y sus vistas. El addon y
el núcleo quedan como antes: eso es lo que significa que el plugin es independiente.

## 3. Registro de módulos

```
 name                    | state     | latest_version
 l10n_pe_accounting_pro  | installed | 18.0.2.0.0
 l10n_pe_edi_unas        | installed | 18.0.1.0.0
 pe_edi_sunat            | installed | 18.0.1.0.0
 partner_autocomplete    | uninstalled          (se quita en cada arranque: incidencia 17)
```

## Carpetas de esta evidencia

| Carpeta | Contenido |
|---|---|
| `sunat-beta/` | **XML, CDR (código 0) y PDF de F009-00000001**, aceptada por SUNAT Beta: el mismo documento |
| `xml-prevalidacion/` | Lote 1: 8 XML (series F099/B099) validados en Nubefact; ver `docs/VALIDACION.md` |
| `xml-lote2/` | Lote 2: 9 XML (F098/B098, FC98, FD98, RA, RC, guía T098) |
| `pdf/` | Representación impresa de 3 casos del lote 2 (factura, gratuita, detracción en dólares). Son muestras generadas aparte, sin el teléfono ni el correo de la empresa de ejemplo: su hash no es el de los XML enviados a Nubefact |

Todos se generaron en la base `odoo_docker` **dentro de una transacción que se deshizo al
final**: no quedaron facturas ni cambió ningún correlativo de la base.
