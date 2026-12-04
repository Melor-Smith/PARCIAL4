# Parcial 4 – Facturación electrónica SUNAT en Odoo 18 (Docker)

Guía paso a paso para levantar Odoo con el addon SUNAT y nuestro plugin, configurar una empresa
de ejemplo y emitir comprobantes. La arquitectura está en [`ARQUITECTURA_PLUGIN.md`](ARQUITECTURA_PLUGIN.md)
y las pruebas en [`VALIDACION.md`](VALIDACION.md).

> **Caso de ejemplo con validación técnica real.** Se usa SUNAT **Beta** (ambiente oficial de
> pruebas) y el **OSE-demo de Nubefact** (OSE autorizado por SUNAT): aplican las mismas reglas
> que producción, pero la empresa es de ejemplo y los comprobantes no tienen efecto tributario.
> No usar contraseñas ni certificados reales.

## 1. Clonar con el addon (submódulo)
```bash
git clone --recurse-submodules https://github.com/larzyor/odoo-despliegue-unas.git
cd odoo-despliegue-unas
# Si ya se clonó sin --recurse-submodules:
git submodule update --init
ls terceros/l10n_pe_accounting_pro      # deben verse pe_edi_sunat y l10n_pe_accounting_pro
```
El addon (de luissalvador1987, uso autorizado por el autor a través del docente) **no se copia**
en este repositorio: `terceros/` es un submódulo de Git fijado al commit `d9318da`, el que se probó.

## 2. Claves y arranque (un solo comando)
```bash
cp .env.example .env
nano .env          # poner claves propias en POSTGRES_PASSWORD, ODOO_MASTER_PASSWORD y ODOO_ADMIN_PASSWORD
openssl rand -base64 18          # una forma de generar cada clave
docker compose up -d
docker compose logs -f odoo      # esperar "HTTP service (werkzeug) running" (3 a 6 min la primera vez)
```
Si una clave sigue en `cambiar`, es otra clave de ejemplo (`odoo`, `admin`…) o tiene menos de 12
caracteres, Odoo **no arranca** y el registro dice cuál corregir.

En el primer arranque, `config/iniciar.sh`:
1. crea la base `odoo_docker`;
2. la deja peruana (idioma es_PE, PEN, plan contable PCGE, IGV 18 %);
3. instala el plugin `l10n_pe_edi_unas`, que arrastra `pe_edi_sunat` y `l10n_pe_accounting_pro`;
4. quita el autocompletado de empresas;
5. configura `report.url` para que el PDF salga con estilos.

Entrar a **http://localhost:8070**: usuario `admin`, clave `ODOO_ADMIN_PASSWORD`. El menú
"Facturación Electrónica SUNAT" ya aparece: el plugin le da el grupo al administrador.

## 3. Certificado de prueba
SUNAT Beta acepta un certificado autofirmado. En WSL o Git Bash (cambiar `<CLAVE>`; **estos
archivos no se suben**: están en `.gitignore`):
```bash
openssl req -x509 -newkey rsa:2048 -nodes -keyout test.key -out test.crt -days 365 -subj "/CN=PRUEBA SUNAT BETA"
openssl pkcs12 -export -out test.pfx -inkey test.key -in test.crt -passout pass:<CLAVE>
```
Facturación Electrónica SUNAT → Configuración → Certificados digitales → Nuevo: subir `test.pfx`,
escribir la clave, marcar *Es de prueba* y pulsar *Validar certificado* (debe quedar "Vigente").

## 4. Ajustes de SUNAT
Facturación Electrónica SUNAT → Configuración → Ajustes: ambiente **Beta / Homologación**,
certificado activo, **Usuario SOL** `MODDATOS` y **Clave SOL** `moddatos` (cada uno en su campo).

## 5. Empresa, cliente y diarios
- **Empresa** (Ajustes → Empresas): `ABC SOFTWARE CORP S.A.C.`, RUC `20600695771` (de
  demostración). En la dirección, elegir **de las listas** el departamento (Huánuco), la provincia
  (Leoncio Prado) y el **distrito** (Rupa-Rupa) y dejar vacío el código postal: así el PDF muestra
  bien la dirección y el XML lleva el ubigeo del emisor (100601). Subir un **logo** (si no, el PDF
  dice "Your logo"). Teléfono y correo **ficticios**: salen al pie del PDF.
- **Cliente:** `BODEGA EL NANDU S.A.C.`, RUC `20123456786`, dirección `Av. José Gálvez N° 123`
  (con tilde y "°" a propósito).
- **Diario de facturas:** Facturación → Configuración → Diarios → marcar *Usa documentos*,
  Serie SUNAT `F009`, Serie para notas de crédito `FC09` y Serie para notas de débito `FD09`.
- **Diario de boletas** (opcional): uno aparte con serie `B009`, `BC09` y `BD09`.

Usar series nuevas: el OSE-demo de Nubefact recuerda cada número por RUC (error 1033).

## 6. Emitir y enviar
Facturación → Clientes → Facturas → Nuevo → cliente, una línea con IGV 18 % → **Confirmar** →
**Generar y enviar a SUNAT**. En la pestaña **SUNAT** debe quedar *Aceptado por SUNAT*, CDR
código 0, la forma de pago y el hash.

| Para emitir… | Hacer en la factura |
|---|---|
| A crédito con cuotas | Elegir un plazo de pago (p. ej. "30% ahora, saldo a 60 días") |
| Exonerada o inafecta | Impuesto "0% Exo" o "0% Ina" |
| Con bonificación gratuita | Línea con su precio normal, **descuento 100 %** e impuesto "0% Gra" |
| Con detracción | Producto con *Bien/servicio sujeto a detracción* (p. ej. 037) y total desde S/ 700. Antes: cuenta del Banco de la Nación en Ajustes → Contabilidad Perú, aprobada como de confianza |
| Con retención del IGV | Cliente con *Es Agente de Retención* marcado (ficha del cliente, pestaña de Contabilidad Perú) y total mayor a S/ 700, sin detracción: el XML lleva la retención del 3 % y el crédito por el monto neto |
| Nota de crédito o débito | Botones *Nota de crédito* o *Nota de débito* de la factura: salen con su serie propia |

## 7. Anular ante SUNAT
En una factura o boleta **aceptada**: botón **Anular ante SUNAT** → se abre la Comunicación de
Baja (facturas) o el Resumen Diario (boletas) → **Enviar a SUNAT** (devuelve un ticket) →
**Consultar ticket**. Si SUNAT acepta, el comprobante queda "Anulado (baja aceptada por SUNAT)" y
se cancela en Odoo. También está en Facturación Electrónica SUNAT → Bajas y resúmenes.

El plazo es de **7 días calendario** desde la emisión: pasado ese plazo el plugin no genera la baja
y avisa que se anule con una nota de crédito. El identificador (`RA-AAAAMMDD-n`, `RC-AAAAMMDD-n`)
sale de una secuencia de Odoo y no se repite.

## 8. Validar el XML
1. En la pestaña SUNAT pulsar **Descargar XML**. No abrirlo ni guardarlo con otro programa.
2. **B y C (esquema y firma):**
   `docker compose exec -T odoo python3 /mnt/scripts/validar_comprobante.py - < archivo.xml`
3. **A (OSE):** https://probar-xml.nubefact.com → opción **OSE**, **Firmar sin marcar**, arrastrar
   el archivo, **ENVIAR**. No pulsar *BeautifyXML*. Debe decir "ACEPTADA" y el `DocumentHash` debe
   ser igual al hash de la pestaña SUNAT.

## Comandos útiles
| Acción | Comando |
|---|---|
| Pruebas automáticas del plugin | `bash scripts/probar_plugin.sh` |
| Actualizar el plugin tras cambiar su código | `docker compose exec odoo odoo -c /tmp/odoo.conf -d odoo_docker -u l10n_pe_edi_unas --stop-after-init --http-port 8099` y luego `docker compose restart odoo` |
| Ver el registro | `docker compose logs -f odoo` |

No usar nunca `docker compose down -v`: borra las bases de datos.

## Errores frecuentes
| Error | Causa | Solución |
|---|---|---|
| El addon no aparece / `terceros/... está vacío` en el registro | Clon sin submódulos | `git submodule update --init` y `docker compose restart odoo` |
| `Copie .env.example a .env` | Falta el `.env` | Paso 2 |
| Nubefact 1033 | Ese número ya se registró con otros datos | Serie nueva |
| Nubefact 2335 o 2377 | Addon sin el plugin | Verificar que `l10n_pe_edi_unas` esté instalado |
| "La factura está sujeta a detracción… Banco de la Nación" | Falta la cuenta de detracciones | Ajustes → Contabilidad Perú → Detracciones |
| "La cuenta bancaria de su empresa no es de confianza" | Regla de Odoo 18 | Aprobar la cuenta en Contactos → Cuentas bancarias |

Más casos en [`INCIDENCIAS.md`](INCIDENCIAS.md).

## Seguridad (despliegue de demostración)
- `iniciar.sh` no arranca si una clave de `.env` es de ejemplo o tiene menos de 12 caracteres; el
  `.env` no se sube al repositorio.
- Odoo solo escucha en este equipo (`127.0.0.1` y `::1`, puerto 8070) y no muestra la lista de bases
  (`list_db = False`).
- Las imágenes tienen versión fija: `postgres:16.16` y `odoo:18.0-20261124`.
- El addon guarda la clave SOL y el certificado en la base; el plugin los oculta a quien no es
  administrador de SUNAT (`models/seguridad.py`).
- El certificado de prueba (`.pfx`, `.key`, `.crt`) no se sube al repositorio.
