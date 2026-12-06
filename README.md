# Odoo 18 en servidor local – Parcial 3 (despliegue) y Parcial 4 (plugin SUNAT)

[![Pruebas del plugin](https://github.com/larzyor/odoo-despliegue-unas/actions/workflows/pruebas.yml/badge.svg)](https://github.com/larzyor/odoo-despliegue-unas/actions/workflows/pruebas.yml)

Curso: Arquitectura de Software – UNAS

## Integrantes
- Salazar Ramos, Jhordy Antonio
- Alvarado Ichpas, Benny Joshua
- Yanac Osorio, Melor Smith
- Herrera Isidro, Franco Andre

## Repositorios y aportes
El trabajo tiene dos versiones con la misma historia de commits:

| Versión | Dónde está | Contenido |
|---|---|---|
| v1, primer avance | Rama `parcial-4` de `github.com/larzyor/odoo-despliegue-unas` y guía en PDF en [`docs/v1/`](docs/v1/README.md) | Despliegue del Parcial 3 y primera integración del addon SUNAT (parche de tildes con script); una factura aceptada |
| v2, trabajo final | Rama `main` de `github.com/larzyor/odoo-despliegue-unas` y de `github.com/Melor-Smith/PARCIAL4` (mismo contenido); informe en [`docs/informe/`](docs/informe/README.md) | v1 + plugin propio `l10n_pe_edi_unas`, despliegue reproducible, pruebas, validación y documentación |

| Integrante | Aporte |
|---|---|
| Salazar Ramos, Jhordy Antonio | Parcial 3 (Docker y WSL); v1 del Parcial 4: instalación del addon, corrección de tildes para Nubefact, guía en PDF y validación de F001-00000008 en SUNAT Beta y Nubefact |
| Yanac Osorio, Melor Smith | v2 del Parcial 4: plugin `l10n_pe_edi_unas`, despliegue reproducible, validación en Nubefact y SUNAT Beta (lotes 1 a 3), pruebas automáticas, integración continua, documentación e informe técnico |
| Alvarado Ichpas, Benny Joshua | *(por completar por el integrante, con su propio commit)* |
| Herrera Isidro, Franco Andre | *(por completar por el integrante, con su propio commit)* |

## Qué contiene
- **Parcial 3:** despliegue de Odoo 18 (secciones A y B de abajo).
- **Parcial 4:** arquitectura plugin. Sobre el mismo despliegue se agrega un addon SUNAT de terceros
  y **un plugin propio del equipo**, `l10n_pe_edi_unas`, que lo corrige y lo completa sin modificar
  su código (sección C).

| Documento | Contenido |
|---|---|
| [`docs/ARQUITECTURA_PLUGIN.md`](docs/ARQUITECTURA_PLUGIN.md) | Núcleo monolítico + addons: diagrama, mecanismos de extensión, flujo de emisión, licencia |
| [`docs/PARCIAL4_SUNAT.md`](docs/PARCIAL4_SUNAT.md) | Guía paso a paso: configurar, emitir, anular y validar |
| [`docs/VALIDACION.md`](docs/VALIDACION.md) | Resultados en Nubefact, XSD, firma y SUNAT Beta; 23 pruebas automáticas e integración continua |
| [`docs/LIMITACIONES.md`](docs/LIMITACIONES.md) | Qué falla en el addon, qué corrige el plugin y qué queda pendiente |
| [`docs/evidencia-plugin/`](docs/evidencia-plugin/README.md) | Cambios en la base de datos, XML y PDF de prueba, y el XML, CDR y PDF de la factura aceptada por SUNAT Beta |
| [`docs/INCIDENCIAS.md`](docs/INCIDENCIAS.md) | Problemas reales, causa, solución y estado |
| [`docs/informe/`](docs/informe/README.md) | **Informe técnico** en formato UNAS (Word y PDF), generado desde el código |

Odoo 18.0 levantado de dos formas, ambas verificadas (app Ventas + cotización en PDF):

| Modo | Puerto | Base de datos |
|------|--------|---------------|
| **A. Docker Compose** (recomendado, puntos extra) | 8070, solo en este equipo | PostgreSQL 16 en contenedor, BD `odoo_docker`, localización Perú |
| **B. Código fuente en WSL (Ubuntu)** | 8069 | PostgreSQL local, BD `odoo_unas` |

El código de Odoo **no** está en este repositorio: se usa la imagen oficial `odoo:18.0-20261124`
(modo A, con fecha para que todo el equipo use la misma) o se clona de `github.com/odoo/odoo`,
rama 18.0 (modo B).

---

## A. Con Docker (un comando)

**Requisitos:** Docker Desktop instalado y abierto (con integración WSL activada si usas WSL) y Git.

### Paso 1. Verificar herramientas
```bash
git --version
docker --version
docker compose version
```
Los tres deben mostrar una versión. Si `docker` falla, abrir Docker Desktop y esperar a que diga "Engine running".

### Paso 2. Clonar el repositorio (con el addon SUNAT, que es un submódulo)
```bash
git clone --recurse-submodules https://github.com/larzyor/odoo-despliegue-unas.git
cd odoo-despliegue-unas
```

### Paso 3. Claves propias (obligatorio)
```bash
cp .env.example .env
nano .env        # cambiar POSTGRES_PASSWORD, ODOO_MASTER_PASSWORD y ODOO_ADMIN_PASSWORD
```
Sin `.env`, `docker compose` se detiene con un aviso: ya no hay claves por defecto (`odoo`/`odoo`).
`.env` no se sube a Git.

### Paso 4. Levantar los servicios
```bash
docker compose up -d
docker compose logs -f odoo     # esperar "HTTP service (werkzeug) running"
```
La primera vez tarda de 3 a 6 minutos: crea la base `odoo_docker` ya peruana (es_PE, PEN, PCGE,
IGV 18 %), instala Ventas, Facturación y el plugin SUNAT (variable `MODULOS` de `.env`; dejarla
vacía para un Odoo solo con Ventas). No hay que crear la base desde el navegador: el gestor de
bases web está desactivado (`list_db = False`) por seguridad.

### Paso 5. Entrar
http://localhost:8070, usuario `admin` y la clave `ODOO_ADMIN_PASSWORD` de `.env`. El puerto solo
escucha en este equipo (127.0.0.1): nadie de la misma red Wi-Fi puede entrar.

### Paso 6. Probar Ventas y el PDF
1. **Ventas** ya viene instalada (la instala el primer arranque).
2. Ventas → Cotizaciones → Nuevo. Elegir cliente (con RUC válido, p. ej. `20123456786`), agregar productos con impuesto **IGV 18%**.
3. Confirmar la cotización y usar **Imprimir** → debe descargarse un PDF.

### Comandos del día a día
| Acción | Comando |
|--------|---------|
| Ver estado | `docker compose ps` |
| Detener (conserva datos) | `docker compose stop` |
| Iniciar de nuevo | `docker compose start` |
| Ver registros de Odoo | `docker compose logs -f odoo` |
| Reiniciar solo Odoo | `docker compose restart odoo` |

> **Nunca usar `docker compose down -v`**: borra las bases de datos. `docker compose down` (sin `-v`) solo elimina los contenedores y conserva los datos.

---

## B. Desde código fuente en WSL (Ubuntu)

**Requisitos:** Windows con WSL2 y Ubuntu. Todos los comandos se ejecutan en la terminal de Ubuntu.

### Paso 1. Instalar PostgreSQL y dependencias
```bash
sudo apt update
sudo apt install -y postgresql git python3-venv python3-dev build-essential \
  libpq-dev libldap2-dev libsasl2-dev libxml2-dev libxslt1-dev libjpeg-dev wget
sudo systemctl enable --now postgresql
systemctl is-active postgresql      # debe responder: active
```
Si `systemctl` no funciona en tu WSL, usar `sudo service postgresql start`.

### Paso 2. Crear el rol y la base de datos (UTF8)
Cambiar `<CLAVE>` por una contraseña tuya:
```bash
sudo -u postgres psql -c "CREATE ROLE odoo WITH LOGIN CREATEDB PASSWORD '<CLAVE>';"
sudo -u postgres createdb -O odoo -E UTF8 -T template0 --locale=C.UTF-8 odoo_unas
psql -h 127.0.0.1 -U odoo -d odoo_unas -c "SHOW server_encoding;"   # debe mostrar UTF8
```

### Paso 3. Clonar Odoo 18 (commit fijo) y crear el entorno con Python 3.12
Odoo 18 funciona con Python 3.10 a 3.12. Ubuntu 26.04 trae una versión más nueva, así que el
entorno se crea con Python 3.12 usando `uv`. El código de Odoo se fija al commit
`8388429f917507f362ce8d710af4a99d8cecac1b` (rama 18.0 al 24/11/2026, la misma fecha que la imagen
Docker `odoo:18.0-20261124`): así todo el equipo ejecuta el mismo código.
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh && source ~/.local/bin/env
mkdir -p ~/odoo18/odoo && cd ~/odoo18/odoo
git init -q && git remote add origin https://github.com/odoo/odoo.git
git fetch --depth 1 origin 8388429f917507f362ce8d710af4a99d8cecac1b
git checkout -q FETCH_HEAD
cd ~/odoo18
uv venv --seed --python 3.12 venv
source venv/bin/activate
python --version                      # debe decir Python 3.12.x
pip install --upgrade pip wheel setuptools
pip install -r odoo/requirements.txt
mkdir custom_addons
```

### Paso 4. Archivo de configuración
Copiar la plantilla desde este repositorio y editarla (reemplazar `<...>` con tus valores; `db_password` = la `<CLAVE>` del paso 2):
```bash
cp <RUTA-DEL-REPO>/odoo.conf.example ~/odoo18/odoo.conf
nano ~/odoo18/odoo.conf
```
Para ver tu usuario: `echo $USER`.

### Paso 5. Inicializar la base de datos
```bash
cd ~/odoo18
source venv/bin/activate
./odoo/odoo-bin -c odoo.conf -d odoo_unas -i base --stop-after-init
```
Termina solo tras unos minutos. Si no hay errores (`grep -c -E "ERROR|CRITICAL" odoo.log` → 0), continuar.

La base nueva trae el usuario `admin` con la contraseña `admin`. Cambiarla **antes** de abrir Odoo
(reemplazar `<CLAVE-ADMIN>` por una propia de 12 caracteres o más):
```bash
echo "env.ref('base.user_admin').password = '<CLAVE-ADMIN>'; env.cr.commit()" \
  | ./odoo/odoo-bin shell -c odoo.conf -d odoo_unas --no-http
```

### Paso 6. Instalar wkhtmltopdf (para PDF)
Ubuntu 26.04 no lo trae en sus repositorios; se usa el paquete de Ubuntu 22.04:
```bash
cd /tmp
wget https://github.com/wkhtmltopdf/packaging/releases/download/0.12.6.1-3/wkhtmltox_0.12.6.1-3.jammy_amd64.deb
sudo apt install -y ./wkhtmltox_0.12.6.1-3.jammy_amd64.deb
wkhtmltopdf --version
```

### Paso 7. Arrancar Odoo
```bash
cd ~/odoo18
source venv/bin/activate
./odoo/odoo-bin -c odoo.conf
```
Abrir http://localhost:8069 — usuario `admin` y la `<CLAVE-ADMIN>` del paso 5. Para detener: `Ctrl+C`.

### Paso 8. Probar Ventas y el PDF
Aplicaciones → instalar **Ventas** → crear cotización → confirmar → Imprimir → se descarga el PDF.
Si aparece un aviso "Unable to find Wkhtmltopdf", **reiniciar Odoo** (Odoo detecta el binario solo al arrancar).

---

## C. Parcial 4: arquitectura plugin con facturación electrónica SUNAT

Sobre el despliegue con Docker (modo A) se cargan dos capas de plugins:

| Capa | Dónde | Qué es |
|---|---|---|
| Addon de terceros | `terceros/l10n_pe_accounting_pro` (submódulo de Git fijado al commit `d9318da`, **sin cambios**) | `pe_edi_sunat` (XML UBL 2.1, firma, envío a SUNAT, CDR) y `l10n_pe_accounting_pro` (PLE, detracciones) |
| Plugin del equipo | `addons/l10n_pe_edi_unas` | Extiende el addon por herencia: XML aceptado por el OSE, Catálogo 05, crédito con cuotas, detracción y gratuitas en el XML, baja y resumen diario, series para notas, secretos protegidos, PDF completo |

Con `docker compose up -d` el plugin se instala solo (paso 4 del modo A). Configuración y emisión:
[`docs/PARCIAL4_SUNAT.md`](docs/PARCIAL4_SUNAT.md).

**Resultado:** el lote definitivo de 12 documentos emitidos con el plugin (facturas gravada,
exonerada, inafecta, a crédito, con detracción, con retención y con bonificación gratuita;
boleta; notas de crédito y débito; Comunicación de Baja y Resumen Diario) recibió CDR 0 de
**SUNAT Beta**; en el OSE-demo de Nubefact se aceptaron 11 y la factura con retención fue
rechazada (3262) porque el cliente de prueba no está en el padrón de agentes de retención
([`lote3`](docs/evidencia-plugin/sunat-beta/lote3/README.md)). Hay 23 pruebas automáticas sin
fallas, que GitHub Actions corre en cada push. La misma
factura exonerada que el addon solo hace rechazar (error 2377) es aceptada con el plugin. La guía
de remisión del addon fallaba en el esquema (0306): corregida, pasa el XSD, y la aceptación final
quedó pendiente por una falla del servidor de SUNAT (5000) ([`docs/VALIDACION.md`](docs/VALIDACION.md)).

**Licencia:** el addon es de su autor (luissalvador1987). El docente gestionó su autorización para
este trabajo, y su código no se copia aquí: se referencia como submódulo. El plugin del equipo es
LGPL-3.

---

## Estructura del repositorio
- `docker-compose.yml`, `.env.example` – despliegue con Docker (claves obligatorias, puerto local, versión fija)
- `config/` – `iniciar.sh` (arranque: base, localización Perú, módulos), `configurar_peru.py`, `odoo.conf`
- `addons/l10n_pe_edi_unas/` – **plugin del equipo** (modelos, vistas, reporte, pruebas en `tests/`)
- `terceros/l10n_pe_accounting_pro/` – addon SUNAT de terceros (submódulo)
- `scripts/validar_comprobante.py` – valida un XML: codificación, XSD UBL 2.1 (`scripts/xsd/`) y firma
- `scripts/probar_plugin.sh` – pruebas automáticas del plugin en una base temporal
- `docs/` – arquitectura, guía, validación, limitaciones, incidencias y evidencias
- `odoo.conf.example` – plantilla de configuración para el modo B
- `docs/capturas/parcial3/` – capturas del Parcial 3 (despliegue); `docs/capturas/parcial4/` – capturas de la emisión del Parcial 4
- `scripts/evidencia/` – scripts que generaron los XML y PDF de `docs/evidencia-plugin/`
- `.github/workflows/pruebas.yml` – integración continua: corre las pruebas del plugin en cada push

## Problemas frecuentes
Ver `docs/INCIDENCIAS.md`.

## Nota
Elaborado con apoyo de herramientas de IA, según lo autorizado por el docente.
