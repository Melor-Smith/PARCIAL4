# Parcial 4 – Facturación electrónica SUNAT en Odoo 18 (Docker)

Requisitos: el despliegue con Docker del README (sección A) funcionando, con la base `odoo_docker` y país Perú. Todos los comandos se ejecutan **en la terminal de Ubuntu (WSL)**, desde la raíz del repositorio (`odoo-despliegue-unas`). No usar Git Bash de Windows: ahí `python3` abre la Tienda de Microsoft y el script del paso 2 no funciona.

> Esta es una guía de demostración: usa el ambiente **Beta** de SUNAT y el validador **OSE-demo** de Nubefact, que no tienen validez legal. El puerto 8070 queda abierto a toda la red y no se deben usar contraseñas ni certificados reales.

## 1. Descargar el addon y copiarlo a `addons/`
El addon tiene licencia OPL-1 y **no se sube a este repositorio**.
```bash
git clone -b 18.0 https://github.com/luissalvador1987/l10n_pe_accounting_pro.git ../sunat-addon
git -C ../sunat-addon checkout d9318da      # versión probada
cp -r ../sunat-addon/pe_edi_sunat ../sunat-addon/l10n_pe_accounting_pro addons/
ls addons        # deben verse las dos carpetas
```
La guía se probó con el commit `d9318da33df7b9d26855a83237d889b865e93c07` (4 de septiembre de 2026, módulo `l10n_pe_accounting_pro` v18.0.2.0.0). El script del paso 2 depende de que la línea 112 de `account_move.py` sea exactamente la de esa versión; si el autor publica una versión nueva, el script avisará que no encuentra la línea y no cambiará nada.

## 2. Corrección de tildes (evita el error 2335 de Nubefact)
El addon original escribe el XML en UTF-8 con tildes directas, y el validador de Nubefact responde «2335 – documento alterado» aunque la firma sea correcta. El script cambia una línea de `addons/pe_edi_sunat/models/account_move.py` para escribir el XML en ASCII (tildes como `&#225;`) con declaración ISO-8859-1. La firma no cambia.
```bash
bash scripts/fix_ascii_xml.sh
```
El script hace una copia `.bak`, avisa si el cambio ya estaba aplicado y no toca nada si no encuentra la línea esperada.

## 3. Reiniciar Odoo y comprobar librerías
```bash
docker compose up -d
docker compose exec odoo python3 -c "import cryptography, OpenSSL, lxml, qrcode; print('ok')"    # debe imprimir ok
docker compose restart odoo
```

## 4. Instalar los módulos
En Odoo: Aplicaciones → Actualizar lista de aplicaciones (modo desarrollador) → buscar «SUNAT» / «Perú» → activar `pe_edi_sunat` y `l10n_pe_accounting_pro`.

## 5. Permisos
Ajustes → Usuarios y empresas → Usuarios → tu usuario administrador → sección *Other* → **Facturación Electrónica SUNAT = Administrador de Facturación Electrónica**. Sin esto no aparece el menú.

## 6. Certificado de prueba
SUNAT Beta no exige un certificado registrado, basta uno autofirmado (cambia `<CLAVE>`; **no subir estos archivos**):
```bash
openssl req -x509 -newkey rsa:2048 -nodes -keyout test.key -out test.crt -days 365 -subj "/CN=PRUEBA SUNAT BETA"
openssl pkcs12 -export -out test.pfx -inkey test.key -in test.crt -passout pass:<CLAVE>
```
Facturación Electrónica SUNAT → Configuración → Certificados digitales → Nuevo: elegir la empresa, subir `test.pfx`, escribir la clave, marcar *Es de prueba (autofirmado)* y pulsar *Validar certificado* (debe quedar «Vigente»).

## 7. Ajustes de SUNAT
Facturación Electrónica SUNAT → Configuración → Ajustes: ambiente **Beta / Homologación**, certificado activo, usuario SOL `MODDATOS` y la contraseña de pruebas del manual de SUNAT.

## 8. Empresa, cliente y serie
- Empresa: nombre `ABC SOFTWARE CORP S.A.C.`, RUC `20600695771` (RUC de demostración).
- Cliente: `BODEGA EL NANDU S.A.C.`, RUC `20123456786`, dirección `Av. José Gálvez N° 123` (con tilde y «°» a propósito, para probar el XML).
- Facturación → Configuración → Diarios → «Facturas de cliente»: marcar *Usa documentos* y Serie SUNAT `F001`.

## 9. Emitir y enviar
Facturación → Clientes → Facturas → Nuevo: cliente, tipo (01) Factura, una línea con IGV 18 % → Confirmar → **Generar y enviar a SUNAT**. En la pestaña SUNAT debe quedar *Aceptado por SUNAT*, CDR código 0, y se pueden descargar el XML y el CDR.

Los archivos se descargan siempre como `l10n_pe_edi_xml_file.xml` y `l10n_pe_edi_cdr_file.zip` (es normal; el módulo no indica el nombre al navegador). Los nombres de SUNAT están en el registro técnico y dentro del .zip del CDR.

## 10. Validar el XML en Nubefact
1. Abrir https://probar-xml.nubefact.com
2. Pegar el contenido del XML descargado, dejar **Firmar sin marcar** y pulsar ENVIAR.
3. No usar el botón *BeautifyXML* ni guardar el XML con formato: cambiar los espacios entre etiquetas rompe la firma.
4. Se espera «ACEPTADA»; el `DocumentHash` de Nubefact debe coincidir con el *DigestValue* que muestra Odoo.

El OSE-demo guarda cada número de comprobante por RUC: si ya se validó una factura con ese número y otros datos, responde el error 1033. En ese caso emitir con un número libre (por ejemplo, confirmar facturas sin enviarlas hasta llegar al siguiente número).

## Errores frecuentes
| Error | Causa | Solución |
|---|---|---|
| No aparece el menú «Facturación Electrónica SUNAT» | El usuario no tiene el grupo del addon | Paso 5 |
| `service "odoo" is not running` | Docker Desktop apagado | Abrir Docker Desktop y `docker compose up -d` |
| Nubefact 2335 «documento alterado» | Tildes escritas directamente en el XML | Paso 2 |
| Nubefact 2010 al marcar *Firmar* | El RUC del emisor no figura activo en el padrón | Usar un RUC de demostración activo |
| Nubefact 1033 | Ese número ya se registró con otros datos | Emitir con un número libre |
| «Private key 'BetaPublicCert' not up…» en el CDR | Certificado propio de SUNAT Beta | Normal; la respuesta es ResponseCode 0 |

No usar nunca `docker compose down -v`: borra las bases de datos.

## Seguridad (despliegue de demostración)
- La clave por defecto de la base de datos es `odoo` (ver `.env.example`); en un uso real hay que cambiarla.
- El puerto 8070 queda abierto a toda la red (`0.0.0.0`).
- La imagen `odoo:18.0` no tiene una versión fija: puede cambiar con el tiempo.
- El addon guarda la clave SOL sin cifrar en la configuración de la empresa.
- El certificado de prueba (`.pfx`, `.key`, `.crt`) no se sube al repositorio.
