# Arquitectura plugin: núcleo monolítico de Odoo + addons

Odoo es un **monolito**: un solo proceso Python, una sola base PostgreSQL y un solo ORM. Pero
casi toda su funcionalidad (Ventas, Contabilidad, la localización de Perú) son **módulos**
que se cargan sobre ese núcleo. Un módulo es un plugin: se agrega una carpeta, se instala desde
*Aplicaciones* y extiende modelos, tablas, pantallas y reportes **sin modificar el código del
núcleo ni el de otros módulos**.

En este trabajo hay tres capas:

```mermaid
flowchart TB
    subgraph N["Núcleo de Odoo 18 (imagen oficial odoo:18.0-20261124)"]
        ORM["ORM + servidor web + PostgreSQL"]
        ACC["account (Facturación)"]
        PE["l10n_pe (Perú: PCGE, IGV, RUC/DNI)"]
        LATAM["l10n_latam_invoice_document, account_debit_note"]
    end
    subgraph T["Addon de terceros (terceros/, submódulo fijado a d9318da, sin cambios)"]
        EDI["pe_edi_sunat<br/>XML UBL 2.1, firma, envío SOAP, CDR, QR"]
        PRO["l10n_pe_accounting_pro<br/>PLE, detracciones, retenciones"]
    end
    subgraph P["Plugin del equipo (addons/l10n_pe_edi_unas)"]
        UNAS["l10n_pe_edi_unas<br/>corrige y conecta los dos módulos"]
    end
    ACC --> PE --> EDI
    LATAM --> EDI
    EDI --> PRO
    EDI --> UNAS
    PRO --> UNAS
    UNAS -- "XML firmado" --> OSE["Nubefact OSE-demo / SUNAT Beta"]
```

Las flechas son la clave `depends` de cada `__manifest__.py`: Odoo instala y carga los módulos
en ese orden.

## Cómo encuentra Odoo los plugins

| Mecanismo | Dónde está | Qué hace |
|---|---|---|
| `addons_path` | `config/iniciar.sh` arma `/mnt/extra-addons,/mnt/terceros/l10n_pe_accounting_pro` | Carpetas donde Odoo busca módulos, además de las del núcleo |
| `__manifest__.py` | Uno por módulo | Nombre, versión, licencia, `depends` y archivos de datos y vistas |
| `depends` | `l10n_pe_edi_unas` → `pe_edi_sunat`, `l10n_pe_accounting_pro` | Orden de carga. Instalar el plugin instala solo sus dependencias |
| Registro de módulos | Tabla `ir_module_module` | Estado de cada módulo (instalado, no instalado, por actualizar) |

## Cómo extiende un plugin sin tocar el código ajeno

| Mecanismo de Odoo | Ejemplo en este proyecto | Efecto en la base |
|---|---|---|
| **Modelo nuevo** (`_name`) | `pe_edi_sunat` crea `pe.edi.certificate`; el plugin crea `l10n_pe_edi_unas.resumen` (bajas y resúmenes) | Tabla nueva |
| **Herencia de modelo** (`_inherit`) | El plugin agrega `l10n_pe_edi_forma_pago` a `account.move` y las series de notas a `account.journal` | Columna nueva en una tabla existente |
| **Sobrescribir un método con `super()`** | `_l10n_pe_edi_generate_and_sign`: el addon genera y firma; el plugin corrige el XML y lo vuelve a firmar con el mismo firmador | Ninguno (comportamiento) |
| **Redefinir un campo** | `groups=` en la clave SOL y en el certificado | Metadatos del campo |
| **`selection_add`** | Estado SUNAT "Anulado (baja aceptada)" | Nuevo valor permitido en una columna existente |
| **Herencia de vista** (`inherit_id` + `xpath`) | Botón "Anular ante SUNAT", forma de pago en la pestaña SUNAT, etiqueta de la clave SOL | Fila en `ir_ui_view` |
| **Herencia de reporte QWeb** | Forma de pago, cuotas, detracción y leyendas en el PDF | Fila en `ir_ui_view` |
| **Datos XML sobre registros ajenos** | Grupo SUNAT para el administrador; formato de papel de la factura | Filas en tablas existentes |
| **Seguridad** | `ir.model.access.csv` y grupos | Filas en `ir_model_access` |

Es **herencia de herencia**: el plugin hereda vistas y métodos de `pe_edi_sunat`, que a su vez
hereda los de `account`. Odoo resuelve la cadena completa al cargar los módulos (MRO de Python
para los métodos, combinación de `xpath` para las vistas).

## Por qué un plugin propio y no un parche al addon

El trabajo inicial corregía las tildes **editando la línea 112** de `pe_edi_sunat` con un
script. Funciona, pero:

1. **Se pierde al actualizar el addon.** `git submodule update` trae el código original y el
   error 2335 vuelve sin aviso.
2. **No se distingue lo ajeno de lo propio.** Si mañana falla la firma, ¿es del autor o del
   parche?
3. **No se puede probar por separado.** El plugin tiene 23 pruebas automáticas propias, entre ellas una **prueba de contrato** que falla si el autor cambia los métodos o el XML de los que depende el plugin (`tests/test_contrato_addon.py`).

Con el plugin, el addon queda **idéntico al commit d9318da** del autor (verificable con
`git -C terceros/l10n_pe_accounting_pro status`), y todo lo nuestro está en una sola carpeta que
se instala o se desinstala.

## Flujo de emisión de una factura

```mermaid
sequenceDiagram
    actor U as Usuario
    participant A as account (núcleo)
    participant E as pe_edi_sunat (addon)
    participant P as l10n_pe_edi_unas (plugin)
    participant S as SUNAT / OSE
    U->>A: Confirmar factura
    A->>A: Número F009-00000002 (serie del diario)
    U->>P: Generar y enviar a SUNAT
    P->>P: Hora de emisión en hora de Lima
    P->>E: super(): XML UBL 2.1 + firma
    E-->>P: XML firmado (UTF-8, OTH, Contado)
    P->>P: Catálogo 05, forma de pago y cuotas, detracción, gratuitas
    P->>E: Firmar de nuevo (mismo firmador y certificado)
    P->>P: Bytes en ASCII + cabecera ISO-8859-1, hash y QR
    P->>E: super(): envío (clave SOL leída con sudo)
    E->>S: sendBill (SOAP)
    S-->>E: CDR (código 0 = aceptado)
```

## Licencia y autorización

- `pe_edi_sunat` y `l10n_pe_accounting_pro` son de su autor (luissalvador1987). El manifiesto
  declara OPL-1 y el README del repositorio dice LGPL-3. **El docente del curso gestionó la
  autorización del autor para usarlo en este trabajo.**
- Aun con esa autorización, el código del autor **no se copia** en este repositorio: se
  referencia como submódulo de Git que apunta a su GitHub y a un commit fijo.
- El plugin `l10n_pe_edi_unas` es código propio del equipo, con licencia LGPL-3.

## Alcance

Es un **caso de ejemplo con validación técnica real**. Los XML los generó Odoo y los aceptaron
el OSE-demo de Nubefact (un OSE autorizado por SUNAT) y SUNAT Beta (el ambiente oficial de
pruebas), con las mismas reglas que en producción. Como la empresa es de ejemplo, esos
comprobantes no tienen efecto tributario. Para producción hacen falta una empresa real, su
clave SOL y un certificado de una entidad acreditada: el código ya tiene la opción
"Producción", lo que falta son esos datos legales.
