# Informe técnico del Parcial 4 (formato UNAS)

`Informe_Parcial4_Arquitectura_Plugin_SUNAT.docx` y su `.pdf`: informe del trabajo con las Normas
de Redacción y Presentación de Documentos Científicos de la UNAS (Res. N.° 067-2021-CU-R-UNAS) y
citas APA 7.

Se genera desde el código, para que cualquier cambio del proyecto se refleje sin rehacer el
documento a mano:

```bash
pip install python-docx pillow pymupdf
python docs/informe/figuras.py           # figuras 1 a 3 (la 3 sale del PDF de F009-00000001)
python docs/informe/generar_informe.py   # Word con portada, índices, resumen, capítulos y anexos
powershell -ExecutionPolicy Bypass -File docs/informe/exportar_pdf.ps1   # Word actualiza índices y exporta a PDF
```

Si `exportar_pdf.ps1` se queda detenido al exportar (pasa cuando Office espera un aviso de inicio
de sesión o de activación), abrir el `.docx` en Word, pulsar F9 con todo seleccionado (Ctrl+E) para
actualizar los índices y usar **Archivo → Exportar → Crear PDF**.

Formato aplicado: A4; márgenes de 3 cm (superior e izquierdo) y 2 cm (derecho e inferior); Times
New Roman 12 pt; interlineado 1,5; sangría de primera línea de 1,27 cm; capítulos en página nueva,
en mayúsculas, negrita y centrados; páginas numeradas desde I. INTRODUCCIÓN, arriba a la derecha,
sin el número en la primera página de cada capítulo; títulos de tabla arriba y de figura abajo;
tablas solo con líneas horizontales; notas de tabla en 8 pt; coma decimal.

**Antes de entregar:** pegar el logotipo oficial de la UNAS en el recuadro de la portada y
verificar el nombre completo del docente. Las figuras 4 a 8 se toman de `docs/capturas/parcial4/`
(capturas del lote 3); si se cambian, volver a generar el informe.
