# Scripts que generaron la evidencia

Se ejecutan con el shell de Odoo dentro del contenedor. Los de los lotes 1 y 2 **no dejan nada en la base**: crean los
comprobantes, generan y firman el XML con el plugin, guardan los archivos en `/tmp` del contenedor
y al final hacen `rollback`. Requieren la configuración de `docs/PARCIAL4_SUNAT.md` (empresa con
certificado, diario F009 y el cliente de RUC 20123456786).

| Script | Genera | Carpeta de `docs/evidencia-plugin/` |
|---|---|---|
| `lote1_prevalidacion.py` | 8 XML, series F099/B099 (incluye el 2b sin la corrección del Catálogo 05) | `xml-prevalidacion/` |
| `lote2_funciones_nuevas.py` | 9 XML, series F098/B098/FC98/FD98, RA, RC y guía | `xml-lote2/` |
| `lote2_guia_remision.py` | La guía T098 en formato GRE 2.0 (versión final) | `xml-lote2/` |
| `lote2_pdf.py` | 3 PDF de muestra sin el teléfono ni el correo de la empresa | `pdf/` |
| `lote3_sunat_beta.py` | **Guarda en la base y envía a SUNAT Beta** 10 comprobantes, la baja y el resumen; deja XML, CDR y PDF | `sunat-beta/lote3/` |

```bash
docker compose exec -T odoo odoo shell -c /tmp/odoo.conf -d odoo_docker --no-http < scripts/evidencia/lote2_funciones_nuevas.py
docker compose cp odoo:/tmp/casos2/. docs/evidencia-plugin/xml-lote2/
```

Cada ejecución produce otro hash (cambian la hora de emisión y la firma): los XML de la carpeta son
los que se enviaron a Nubefact, y sus hashes están en `docs/VALIDACION.md`. La evidencia
definitiva, emitida en Odoo y enviada a SUNAT Beta con su CDR, es la del lote 3 (Fase 2).
