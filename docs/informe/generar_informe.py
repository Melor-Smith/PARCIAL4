# -*- coding: utf-8 -*-
"""Genera el informe técnico del Parcial 4 en Word con las Normas de Redacción de la UNAS
(Res. N.° 067-2021-CU-R-UNAS) y citas APA 7.

    pip install python-docx pillow pymupdf
    python docs/informe/figuras.py          # figuras (PNG)
    python docs/informe/generar_informe.py  # Informe_Parcial4.docx
    powershell -File docs/informe/exportar_pdf.ps1   # actualiza índices y exporta a PDF (Word)

Formato aplicado: A4; márgenes 3 cm (superior e izquierdo) y 2 cm (derecho e inferior); Times New
Roman 12 pt; interlineado 1,5; sangría de primera línea de 1,27 cm; texto justificado; capítulos
en página nueva, en mayúsculas, negrita y centrados; numeración desde I. INTRODUCCIÓN, arriba a la
derecha, sin imprimirse en la primera página de cada capítulo; títulos de tabla arriba y de figura
abajo; notas de tabla en 8 pt; coma decimal y espacio como separador de miles.
"""
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

AQUI = Path(__file__).resolve().parent
FIGURAS = AQUI / 'figuras'
CAPTURAS = AQUI.parent / 'capturas' / 'parcial4'
SALIDA = AQUI / 'Informe_Parcial4_Arquitectura_Plugin_SUNAT.docx'
FUENTE = 'Times New Roman'
NEGRO = RGBColor(0, 0, 0)

TITULO = 'ARQUITECTURA PLUGIN PARA LA FACTURACIÓN ELECTRÓNICA SUNAT EN ODOO 18'
TITULO_EN = 'Plugin architecture for SUNAT electronic invoicing in Odoo 18'


# ----------------------------------------------------------------------------------------------
# Utilidades de formato
# ----------------------------------------------------------------------------------------------
def fijar_fuente(estilo, tamano=12, negrita=None, cursiva=None):
    estilo.font.name = FUENTE
    estilo.font.size = Pt(tamano)
    estilo.font.color.rgb = NEGRO
    if negrita is not None:
        estilo.font.bold = negrita
    if cursiva is not None:
        estilo.font.italic = cursiva
    rpr = estilo.element.get_or_add_rPr()
    fuentes = rpr.find(qn('w:rFonts'))
    if fuentes is None:
        fuentes = OxmlElement('w:rFonts')
        rpr.append(fuentes)
    for atributo in ('w:ascii', 'w:hAnsi', 'w:eastAsia', 'w:cs'):
        fuentes.set(qn(atributo), FUENTE)
    for atributo in ('w:asciiTheme', 'w:hAnsiTheme', 'w:eastAsiaTheme', 'w:cstheme'):
        if fuentes.get(qn(atributo)) is not None:
            del fuentes.attrib[qn(atributo)]


def configurar_estilos(documento):
    normal = documento.styles['Normal']
    fijar_fuente(normal)
    formato = normal.paragraph_format
    formato.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    formato.space_before = Pt(0)
    formato.space_after = Pt(0)
    formato.first_line_indent = Cm(1.27)
    formato.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    for nivel, (centrado, negrita) in {1: (True, True), 2: (False, True), 3: (False, False)}.items():
        estilo = documento.styles['Heading %d' % nivel]
        fijar_fuente(estilo, 12, negrita=negrita, cursiva=False)
        f = estilo.paragraph_format
        f.alignment = WD_ALIGN_PARAGRAPH.CENTER if centrado else WD_ALIGN_PARAGRAPH.LEFT
        f.first_line_indent = Cm(0)
        f.left_indent = Cm(0)
        f.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
        f.space_before = Pt(0 if nivel == 1 else 12)
        f.space_after = Pt(12 if nivel == 1 else 6)
        f.keep_with_next = True

    for nombre in ('TOC 1', 'TOC 2', 'TOC 3', 'table of figures'):
        try:
            estilo = documento.styles[nombre]
        except KeyError:
            estilo = documento.styles.add_style(nombre, 1)
        fijar_fuente(estilo, 12)
        estilo.paragraph_format.first_line_indent = Cm(0)
        estilo.paragraph_format.left_indent = Cm({'TOC 2': 1, 'TOC 3': 2}.get(nombre, 0))


def campo(parrafo, instruccion, texto='(clic derecho → Actualizar campo)'):
    """Inserta un campo de Word (PAGE, TOC, SEQ…)."""
    def fld(tipo):
        elemento = OxmlElement('w:fldChar')
        elemento.set(qn('w:fldCharType'), tipo)
        return elemento
    corrida = parrafo.add_run()
    corrida._r.append(fld('begin'))
    instr = OxmlElement('w:instrText')
    instr.set(qn('xml:space'), 'preserve')
    instr.text = ' %s ' % instruccion
    corrida._r.append(instr)
    corrida._r.append(fld('separate'))
    resultado = parrafo.add_run(texto)
    resultado._r.append(fld('end'))
    return resultado


def parrafo(documento, texto='', negrita=False, centrado=False, sangria=True, tamano=None, cursiva=False):
    p = documento.add_paragraph()
    if centrado:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if not sangria:
        p.paragraph_format.first_line_indent = Cm(0)
    if texto:
        agregar_texto(p, texto, negrita=negrita, tamano=tamano, cursiva=cursiva)
    return p


def agregar_texto(p, texto, negrita=False, tamano=None, cursiva=False):
    """Admite **negrita** y `código` (en cursiva) dentro del texto."""
    partes = []
    buffer, modo, i = '', None, 0
    while i < len(texto):
        if texto.startswith('**', i):
            partes.append((buffer, modo)); buffer = ''
            modo = None if modo == 'b' else 'b'
            i += 2
            continue
        if texto[i] == '`':
            partes.append((buffer, modo)); buffer = ''
            modo = None if modo == 'c' else 'c'
            i += 1
            continue
        buffer += texto[i]
        i += 1
    partes.append((buffer, modo))
    for contenido, estilo in partes:
        if not contenido:
            continue
        corrida = p.add_run(contenido)
        corrida.bold = negrita or estilo == 'b'
        corrida.italic = cursiva or estilo == 'c'
        if tamano:
            corrida.font.size = Pt(tamano)
    return p


def titulo_sin_indice(documento, texto):
    """Títulos del pre cuerpo (ÍNDICE, RESUMEN…): centrados y en negrita, fuera del índice."""
    p = parrafo(documento, texto, negrita=True, centrado=True, sangria=False)
    p.paragraph_format.space_after = Pt(12)
    return p


def salto_de_pagina(documento):
    documento.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def leyenda(documento, tipo, texto):
    """«Tabla N.» / «Figura N.» en negrita, con campo SEQ para los índices, y sangría francesa."""
    p = documento.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    f = p.paragraph_format
    f.first_line_indent = Cm(-1.75 if tipo == 'Tabla' else -1.95)
    f.left_indent = Cm(1.75 if tipo == 'Tabla' else 1.95)
    f.line_spacing_rule = WD_LINE_SPACING.SINGLE
    f.space_before = Pt(6 if tipo == 'Tabla' else 4)
    f.space_after = Pt(4 if tipo == 'Tabla' else 12)
    f.keep_with_next = tipo == 'Tabla'
    corrida = p.add_run(tipo + ' ')
    corrida.bold = True
    numero = campo(p, 'SEQ %s \\* ARABIC' % tipo, '1')
    numero.bold = True
    punto = p.add_run('.\t')
    punto.bold = True
    agregar_texto(p, texto)
    return p


def bordes_horizontales(tabla):
    """Solo líneas horizontales: arriba, bajo el encabezado y al final (Art. 12)."""
    propiedades = tabla._tbl.tblPr
    bordes = OxmlElement('w:tblBorders')
    for lado in ('top', 'bottom'):
        borde = OxmlElement('w:%s' % lado)
        borde.set(qn('w:val'), 'single')
        borde.set(qn('w:sz'), '8')
        borde.set(qn('w:color'), '000000')
        bordes.append(borde)
    for lado in ('left', 'right', 'insideH', 'insideV'):
        borde = OxmlElement('w:%s' % lado)
        borde.set(qn('w:val'), 'nil')
        bordes.append(borde)
    propiedades.append(bordes)
    for celda in tabla.rows[0].cells:
        tcpr = celda._tc.get_or_add_tcPr()
        tc_bordes = OxmlElement('w:tcBorders')
        borde = OxmlElement('w:bottom')
        borde.set(qn('w:val'), 'single')
        borde.set(qn('w:sz'), '6')
        borde.set(qn('w:color'), '000000')
        tc_bordes.append(borde)
        tcpr.append(tc_bordes)


def tabla(documento, titulo, encabezados, filas, anchos, nota=None, tamano=10):
    leyenda(documento, 'Tabla', titulo)
    t = documento.add_table(rows=1, cols=len(encabezados))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for fila_datos, es_encabezado in [(encabezados, True)] + [(f, False) for f in filas]:
        celdas = t.rows[0].cells if es_encabezado else t.add_row().cells
        for indice, (celda, valor) in enumerate(zip(celdas, fila_datos)):
            celda.width = Cm(anchos[indice])
            p = celda.paragraphs[0]
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            agregar_texto(p, str(valor), negrita=es_encabezado, tamano=tamano)
    encabezado = t.rows[0]._tr.get_or_add_trPr()
    repetir = OxmlElement('w:tblHeader')
    encabezado.append(repetir)
    bordes_horizontales(t)
    if nota:
        p = documento.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(10)
        agregar_texto(p, nota, tamano=8)
    else:
        documento.add_paragraph().paragraph_format.space_after = Pt(4)
    return t


def figura(documento, archivo, titulo, ancho_cm=15.5):
    p = documento.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.keep_with_next = True
    ruta = archivo if isinstance(archivo, Path) else FIGURAS / archivo
    p.add_run().add_picture(str(ruta), width=Cm(ancho_cm))
    leyenda(documento, 'Figura', titulo)


def vinetas(documento, elementos):
    for elemento in elementos:
        p = documento.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(-0.5)
        p.paragraph_format.left_indent = Cm(1.27)
        agregar_texto(p, '–\u00a0' + elemento)


def codigo(documento, lineas):
    for linea in lineas:
        p = documento.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.left_indent = Cm(1)
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        corrida = p.add_run(linea)
        corrida.font.name = 'Courier New'
        corrida.font.size = Pt(9)


# ----------------------------------------------------------------------------------------------
# Secciones y numeración de páginas (Art. 07)
# ----------------------------------------------------------------------------------------------
def configurar_pagina(seccion):
    seccion.page_width, seccion.page_height = Cm(21), Cm(29.7)
    seccion.top_margin, seccion.left_margin = Cm(3), Cm(3)
    seccion.bottom_margin, seccion.right_margin = Cm(2), Cm(2)
    seccion.header_distance = Cm(2)
    seccion.footer_distance = Cm(1.2)


def nueva_seccion_de_capitulo(documento, primera=False):
    """Cada capítulo en una sección nueva con «primera página distinta»: la primera página
    cuenta en la numeración, pero su número no se imprime. La primera sección del cuerpo
    reinicia la numeración en 1 y define el encabezado; las siguientes lo heredan."""
    seccion = documento.add_section(WD_SECTION.NEW_PAGE)
    configurar_pagina(seccion)
    seccion.different_first_page_header_footer = True
    # Una sección nueva copia las propiedades de la anterior, incluido "empezar en 1": solo la de
    # I. INTRODUCCIÓN lo lleva; las demás continúan la numeración.
    for previo in seccion._sectPr.findall(qn('w:pgNumType')):
        seccion._sectPr.remove(previo)
    if primera:
        numeracion = OxmlElement('w:pgNumType')
        numeracion.set(qn('w:start'), '1')
        seccion._sectPr.append(numeracion)
        seccion.header.is_linked_to_previous = False
        seccion.first_page_header.is_linked_to_previous = False
        cabecera = seccion.header.paragraphs[0]
        cabecera.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        cabecera.paragraph_format.first_line_indent = Cm(0)
        numero = campo(cabecera, 'PAGE', '1')
        numero.font.name = FUENTE
        numero.font.size = Pt(12)
        seccion.first_page_header.paragraphs[0].text = ''
    return seccion


def capitulo(documento, texto, primera=False):
    nueva_seccion_de_capitulo(documento, primera)
    documento.add_heading(texto, level=1)


# ----------------------------------------------------------------------------------------------
# Contenido
# ----------------------------------------------------------------------------------------------
def portada(documento):
    # Cada nombre en una sola línea, centrado: 18, 15 y 14 pt. La escuela, a 14 pt, no entra en los
    # 16 cm de ancho útil, por eso se condensa el espaciado entre caracteres (1 pt).
    for texto, tamano, condensar in (('UNIVERSIDAD NACIONAL AGRARIA DE LA SELVA', 18, 0),
                                     ('FACULTAD DE INGENIERÍA EN INFORMÁTICA Y SISTEMAS', 15, 0),
                                     ('ESCUELA PROFESIONAL DE INGENIERÍA EN INFORMÁTICA Y SISTEMAS', 14, 1)):
        p = parrafo(documento, texto, negrita=True, centrado=True, sangria=False, tamano=tamano)
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
        p.paragraph_format.space_after = Pt(6)
        if condensar:
            for run in p.runs:
                espaciado = OxmlElement('w:spacing')
                espaciado.set(qn('w:val'), str(-20 * condensar))  # en veinteavos de punto
                # En el orden que exige OOXML: antes del tamaño de letra.
                run._r.get_or_add_rPr().insert_element_before(
                    espaciado, 'w:w', 'w:kern', 'w:position', 'w:sz', 'w:szCs', 'w:highlight',
                    'w:u', 'w:effect', 'w:vertAlign', 'w:lang')
    # Logotipos de la UNAS y de la escuela, lado a lado en un solo párrafo centrado (sin tabla).
    p = documento.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_before = Pt(12)
    p.add_run().add_picture(str(FIGURAS / 'logo_unas.png'), height=Cm(4))
    p.add_run('   ')
    p.add_run().add_picture(str(FIGURAS / 'logo_informatica_sistemas.png'), height=Cm(4))

    for texto, negrita, espacio in (('', False, 12), ('INFORME TÉCNICO – PARCIAL 4', True, 12),
                                    (TITULO, True, 24)):
        p = parrafo(documento, texto, negrita=negrita, centrado=True, sangria=False)
        p.paragraph_format.space_after = Pt(espacio)

    datos = [
        ('Curso', 'Arquitectura de Software'),
        ('Docente', 'Solís Bonifacio, Hubel'),
        ('Integrantes', 'Salazar Ramos, Jhordy Antonio'),
        ('', 'Alvarado Ichpas, Benny Joshua'),
        ('', 'Yanac Osorio, Melor Smith'),
        ('', 'Herrera Isidro, Franco Andre'),
        ('Repositorio', 'https://github.com/larzyor/odoo-despliegue-unas'),
        ('Lugar de ejecución', 'Tingo María, Leoncio Prado, Huánuco'),
    ]
    # Bloque de datos con tabulaciones: etiqueta en negrita, dos puntos y valor alineados.
    for etiqueta, valor in datos:
        p = documento.add_paragraph()
        formato = p.paragraph_format
        formato.first_line_indent = Cm(0)
        formato.left_indent = Cm(1)
        formato.line_spacing_rule = WD_LINE_SPACING.SINGLE
        formato.space_after = Pt(2)
        formato.tab_stops.add_tab_stop(Cm(5))
        formato.tab_stops.add_tab_stop(Cm(5.6))
        if etiqueta:
            agregar_texto(p, etiqueta, negrita=True)
            agregar_texto(p, '	:	' + valor)
        else:
            agregar_texto(p, '		' + valor)
    for texto, espacio in (('', 60), ('Tingo María – Perú', 0), ('Diciembre, 2026', 0)):
        p = parrafo(documento, texto, centrado=True, sangria=False)
        p.paragraph_format.space_before = Pt(espacio)


def indices(documento):
    salto_de_pagina(documento)
    titulo_sin_indice(documento, 'ÍNDICE')
    p = parrafo(documento, sangria=False)
    campo(p, 'TOC \\o "1-3" \\h \\z \\u', 'Índice: abrir en Word y actualizar campos (F9).')
    salto_de_pagina(documento)
    titulo_sin_indice(documento, 'ÍNDICE DE TABLAS')
    p = parrafo(documento, sangria=False)
    campo(p, 'TOC \\h \\z \\c "Tabla"', 'Índice de tablas: actualizar campos (F9).')
    salto_de_pagina(documento)
    titulo_sin_indice(documento, 'ÍNDICE DE FIGURAS')
    p = parrafo(documento, sangria=False)
    campo(p, 'TOC \\h \\z \\c "Figura"', 'Índice de figuras: actualizar campos (F9).')


def resumen(documento):
    salto_de_pagina(documento)
    titulo_sin_indice(documento, 'RESUMEN')
    parrafo(documento, (
        'El Parcial 4 del curso de Arquitectura de Software pidió integrar el addon de facturación '
        'electrónica `l10n_pe_accounting_pro` al despliegue de Odoo 18 hecho con Docker. El objetivo '
        'fue extender el núcleo monolítico de Odoo mediante módulos (plugins), sin modificar su código '
        'ni el del addon de terceros, y emitir comprobantes que cumplan las reglas de la '
        'Superintendencia Nacional de Aduanas y de Administración Tributaria (SUNAT). Se analizó el '
        'código del addon, se desarrolló un módulo propio que lo extiende por herencia de modelos, '
        'vistas y reportes, y se validó cada comprobante con cuatro criterios: el operador de '
        'servicios electrónicos (OSE) de demostración de Nubefact, el esquema XSD de UBL 2.1, la firma '
        'XMLDSig y el ambiente Beta de SUNAT. El análisis encontró defectos reales: codificación del '
        'XML, códigos del Catálogo 05, ausencia de crédito con cuotas, de detracción, de retención y de '
        'anulaciones, y secretos legibles por cualquier usuario. El módulo propio los corrigió: los 12 '
        'documentos del lote definitivo, entre facturas, boleta, notas, comunicación de baja y resumen '
        'diario, obtuvieron su constancia de recepción de SUNAT Beta; 15 documentos de prueba fueron '
        'aceptados por el OSE con el mismo resumen criptográfico que generó Odoo; y 23 pruebas '
        'automáticas, ejecutadas en integración continua, verifican las correcciones. Se concluye que la arquitectura de '
        'plugins permite corregir y ampliar un componente de terceros de forma aislada, reproducible y '
        'verificable.'))
    parrafo(documento, '**Palabras clave:** comprobante de pago, firma digital, herencia de módulos, '
                       'operador de servicios electrónicos, UBL 2.1.', sangria=False)

    salto_de_pagina(documento)
    titulo_sin_indice(documento, 'ABSTRACT')
    parrafo(documento, '**%s**' % TITULO_EN, centrado=True, sangria=False)
    parrafo(documento, (
        'The fourth assignment of the Software Architecture course required adding the '
        '`l10n_pe_accounting_pro` electronic invoicing add-on to the Odoo 18 deployment built with '
        'Docker. The goal was to extend Odoo\'s monolithic core through modules (plugins), without '
        'changing its code or the third-party add-on, and to issue documents that comply with the rules '
        'of the Peruvian tax authority (SUNAT). The add-on code was analysed, a custom module was built '
        'that extends it through model, view and report inheritance, and every document was validated '
        'with four criteria: the Nubefact demo electronic services operator (OSE), the UBL 2.1 XSD '
        'schema, the XMLDSig signature and the SUNAT Beta environment. The analysis found real defects: '
        'XML encoding, Catalogue 05 codes, and missing instalment credit, withholding, detraction and '
        'voiding documents, as well as secrets readable by any user. The custom module fixed them: the '
        '12 documents of the final batch, including invoices, a sales receipt, notes, a voiding '
        'notice and a daily summary, obtained their SUNAT Beta receipt; 15 test documents were accepted '
        'by the OSE with the same digest produced by Odoo; and 23 automated tests, run in continuous '
        'integration, verify the fixes. Plugin architecture makes it possible to fix and extend a third-party component in an '
        'isolated, reproducible and verifiable way.'))
    parrafo(documento, '**Keywords:** payment document, digital signature, module inheritance, '
                       'electronic services operator, UBL 2.1.', sangria=False)


def introduccion(documento):
    capitulo(documento, 'I. INTRODUCCIÓN', primera=True)
    for texto in (
        'Las empresas peruanas que emiten comprobantes electrónicos dependen de un sistema de gestión '
        'que genere el documento en el formato que exige la administración tributaria, lo firme y lo '
        'envíe para su validación. Odoo es un sistema de gestión empresarial de código abierto cuyo '
        'núcleo es monolítico: un solo proceso, una sola base de datos y un solo motor de acceso a '
        'datos. Sin embargo, casi toda su funcionalidad se organiza en módulos que se agregan sobre ese '
        'núcleo. La facturación electrónica peruana no viene completa en la edición comunitaria, por lo '
        'que se recurre a módulos de terceros, como el addon `l10n_pe_accounting_pro`, cuyo código no '
        'controla quien lo instala.',
        'El problema que aborda este trabajo es cómo incorporar un módulo de terceros a un despliegue de '
        'Odoo 18 y, cuando ese módulo no cumple todas las reglas tributarias, corregirlo sin modificar '
        'su código ni el de Odoo, de modo que la solución sobreviva a las actualizaciones del autor y '
        'pueda comprobarse de forma independiente. Editar directamente el código ajeno resuelve el '
        'síntoma, pero la corrección se pierde en la siguiente actualización y no se puede distinguir '
        'lo propio de lo ajeno.',
        'Este informe presenta la versión final del trabajo. Un primer avance del grupo (Alvarado Ichpas '
        'et al., 2026), preparado por Salazar Ramos, instaló el addon en el despliegue, configuró los '
        'permisos y un certificado de prueba, y logró que la factura F001-00000008 fuera aceptada por '
        'SUNAT Beta y por el operador de demostración de Nubefact. Para ello modificó una línea del '
        'código del addon y dejó registradas como limitaciones el código del Catálogo 05, la venta al '
        'crédito, la detracción y las bajas. La versión final parte de ese avance y resuelve esas '
        'limitaciones con un plugin propio, sin modificar el addon; el primer avance se conserva en '
        '`docs/v1/` del repositorio.',
        'El trabajo se justifica porque muestra, sobre un caso real, el valor de la arquitectura de '
        'plugins: el addon de terceros y el módulo del equipo conviven como capas independientes, cada '
        'una con su origen, su licencia y sus pruebas. Además, cada corrección se respalda con la '
        'respuesta de un operador de servicios electrónicos autorizado y con pruebas automáticas, y no '
        'solo con la afirmación de que funciona.',
        'El alcance comprende un caso de ejemplo con validación técnica real: la empresa es de '
        'demostración, los comprobantes se validan en el ambiente Beta de SUNAT y en el operador de '
        'demostración de Nubefact, y no tienen efecto tributario. Se cubren facturas, boletas, notas de '
        'crédito y de débito, la comunicación de baja, el resumen diario y la guía de remisión. El paso a '
        'producción requiere datos legales de una empresa real y queda fuera del alcance.',
    ):
        parrafo(documento, texto)

    documento.add_heading('1.1 Objetivo general', level=2)
    parrafo(documento, 'Integrar el addon de facturación electrónica `l10n_pe_accounting_pro` al '
                       'despliegue de Odoo 18 mediante una arquitectura de plugins que corrija y '
                       'complete su comportamiento sin modificar el código de Odoo ni el del addon.')
    documento.add_heading('1.2 Objetivos específicos', level=2)
    vinetas(documento, [
        'Desplegar Odoo 18 y el addon de forma reproducible, con versiones fijas y configuración segura.',
        'Analizar el código del addon frente a las reglas de SUNAT e identificar sus defectos.',
        'Desarrollar un módulo propio que corrija los defectos por herencia de modelos, vistas y reportes.',
        'Validar los comprobantes generados con el OSE de demostración, el esquema XSD, la firma digital '
        'y el ambiente Beta de SUNAT.',
        'Verificar las correcciones con pruebas automáticas ejecutadas en integración continua.',
    ])


def revision_literatura(documento):
    capitulo(documento, 'II. REVISIÓN DE LITERATURA')
    documento.add_heading('2.1 Arquitectura monolítica y arquitectura de plugins', level=2)
    parrafo(documento, (
        'Richards y Ford (2020) describen la arquitectura de microkernel, o de plugins, como un sistema '
        'central mínimo al que se agregan componentes independientes que extienden su funcionalidad. El '
        'sistema central define los puntos de extensión y el registro de componentes; cada plugin '
        'contiene su propia lógica y puede agregarse o retirarse sin alterar el núcleo. Esta '
        'organización es compatible con un despliegue monolítico: todo se ejecuta en un mismo proceso, '
        'pero el código se divide en unidades que se instalan por separado.'))
    documento.add_heading('2.2 Módulos de Odoo', level=2)
    parrafo(documento, (
        'En Odoo, cada módulo es una carpeta con un archivo `__manifest__.py` que declara su nombre, '
        'su versión, su licencia, sus dependencias (`depends`) y sus archivos de datos y vistas (Odoo '
        'S.A., 2024). El servidor busca los módulos en las carpetas indicadas por `addons_path` y los '
        'carga en el orden de sus dependencias. Un módulo puede crear modelos nuevos (`_name`), que '
        'generan tablas nuevas, o extender modelos existentes (`_inherit`), que agregan columnas a '
        'tablas existentes; puede sobrescribir métodos y llamar a la versión original con `super()`, y '
        'heredar vistas y reportes mediante expresiones `xpath`.'))
    documento.add_heading('2.3 Comprobantes electrónicos en formato UBL 2.1', level=2)
    parrafo(documento, (
        'El lenguaje universal de negocios (UBL, por sus siglas en inglés) versión 2.1 define los '
        'esquemas XML de documentos comerciales como la factura, la nota de crédito, la nota de débito y '
        'la guía de despacho (Organization for the Advancement of Structured Information Standards '
        '[OASIS], 2013). SUNAT adopta UBL 2.1 y lo complementa con catálogos de códigos propios: el '
        'Catálogo 05 fija, para cada tributo, su código, su nombre y su código internacional; por '
        'ejemplo, el exonerado (9997) se declara con `VAT` y el inafecto (9998) con `FRE` (Superintendencia '
        'Nacional de Aduanas y de Administración Tributaria [SUNAT], 2017).'))
    documento.add_heading('2.4 Firma digital XML', level=2)
    parrafo(documento, (
        'Cada comprobante se firma con la firma XML (XMLDSig) de tipo envuelta: el resumen '
        'criptográfico (`DigestValue`) se calcula sobre el documento sin la firma, en su forma canónica, '
        'y luego se firma con la llave privada del certificado (World Wide Web Consortium [W3C], 2008). '
        'La forma canónica normaliza la representación del XML, de modo que dos archivos con distinta '
        'codificación de caracteres pero el mismo contenido producen el mismo resumen (W3C, 2001).'))
    documento.add_heading('2.5 Forma de pago, detracción y retención', level=2)
    parrafo(documento, (
        'Desde 2021 la factura debe indicar si la venta es al contado o al crédito y, en este caso, el '
        'monto neto pendiente de pago y cada cuota con su fecha de vencimiento (SUNAT, 2020). Las '
        'operaciones sujetas al Sistema de Pago de Obligaciones Tributarias (SPOT) llevan el código del '
        'bien o servicio, el porcentaje, el monto de la detracción y la cuenta del Banco de la Nación '
        '(SUNAT, 2004). Cuando el cliente es agente de retención del impuesto general a las ventas '
        '(IGV), retiene el 3 % de las operaciones mayores a S/ 700, salvo que estén sujetas a detracción '
        '(SUNAT, 2002).'))


def materiales_metodos(documento):
    capitulo(documento, 'III. MATERIALES Y MÉTODOS')
    documento.add_heading('3.1 Lugar de ejecución', level=2)
    parrafo(documento, (
        'El trabajo se desarrolló en la ciudad de Tingo María, provincia de Leoncio Prado, departamento '
        'de Huánuco, en equipos personales de los integrantes. La validación se hizo en servicios '
        'remotos: el ambiente Beta de SUNAT y el OSE de demostración de Nubefact.'))
    documento.add_heading('3.2 Material y métodos', level=2)
    documento.add_heading('3.2.1 Materiales y equipos', level=3)
    parrafo(documento, (
        'Se usó una computadora con Windows 11 y Docker Desktop 29.8.2; la imagen oficial '
        '`odoo:18.0-20261124` de Odoo 18 y `postgres:16.16`; el addon `l10n_pe_accounting_pro` en el '
        'commit `d9318da` como submódulo de Git; Python 3.12 para el modo desde código fuente; un '
        'certificado digital autofirmado RSA de 2048 bits para el ambiente Beta; el sitio '
        'probar-xml.nubefact.com; los esquemas XSD de UBL 2.1 de OASIS; y GitHub con GitHub Actions '
        'para el control de versiones y la integración continua.'))
    documento.add_heading('3.2.2 Metodología', level=3)
    pasos = [
        ('Despliegue reproducible (objetivo específico 1).',
         'Se describió el despliegue en un archivo `docker-compose.yml` con versiones fijas, claves '
         'obligatorias en un archivo `.env` y un script de arranque que crea la base con la '
         'localización peruana e instala los módulos. La reproducibilidad se comprobó levantando una '
         'copia limpia del repositorio en un proyecto aislado.'),
        ('Análisis del addon (objetivo específico 2).',
         'Se revisó el código del addon frente a los catálogos y resoluciones de SUNAT y se confirmó '
         'cada hallazgo con una prueba o con la respuesta del OSE.'),
        ('Desarrollo del plugin (objetivo específico 3).',
         'Se creó el módulo `l10n_pe_edi_unas`, que depende de los dos módulos del addon y los extiende '
         'por herencia, sin copiar ni modificar su código.'),
        ('Validación (objetivo específico 4).',
         'Cada XML se validó con cuatro criterios: el OSE de demostración de Nubefact, con la opción '
         '«Firmar» desactivada; el esquema XSD de UBL 2.1; la firma XMLDSig; y el ambiente Beta de '
         'SUNAT. Se exigió que el resumen que devuelve el OSE fuera igual al que muestra Odoo.'),
        ('Pruebas automáticas (objetivo específico 5).',
         'Se escribieron pruebas de Odoo que generan, firman y verifican comprobantes en una base '
         'temporal, y un flujo de GitHub Actions que las ejecuta en cada cambio.'),
    ]
    for titulo, texto in pasos:
        parrafo(documento, '**%s** %s' % (titulo, texto))


def resultados(documento):
    capitulo(documento, 'IV. RESULTADOS Y DISCUSIÓN')

    documento.add_heading('4.1 Despliegue reproducible', level=2)
    parrafo(documento, (
        'La **Tabla 1** resume los componentes del despliegue. Un solo comando, `docker compose up -d`, '
        'crea la base peruana e instala el plugin, que arrastra al addon por sus dependencias. El '
        'despliegue se levantó desde una copia limpia del repositorio, en un proyecto aislado, y las '
        'pruebas automáticas pasaron también en esa copia.'))
    tabla(documento, 'Componentes y configuración del despliegue.',
          ['Componente', 'Configuración', 'Motivo'],
          [['Odoo', 'Imagen `odoo:18.0-20261124`', 'Versión fija: todo el equipo ejecuta la misma'],
           ['PostgreSQL', '`postgres:16.16`, base en UTF8, sin puerto publicado', 'Requisito de Odoo y seguridad'],
           ['Arranque', '`config/iniciar.sh`, espera a que la base esté lista (`service_healthy`)',
            'Base peruana y módulos sin pasos manuales'],
           ['Claves', '`.env` obligatorio; se rechazan claves de ejemplo o de menos de 12 caracteres',
            'Sin claves por defecto'],
           ['Red', 'Puerto solo en 127.0.0.1 y ::1; gestor de bases desactivado (`list_db = False`)',
            'Nadie de la red local entra a Odoo'],
           ['Addon', 'Submódulo de Git fijado al commit `d9318da`', 'Origen verificable y sin copiar código ajeno']],
          [3, 7, 6])

    documento.add_heading('4.2 Arquitectura de plugins', level=2)
    parrafo(documento, (
        'La **Figura 1** muestra las tres capas: el núcleo de Odoo, el addon de terceros y el plugin '
        'del equipo, unidas por la clave `depends` de cada manifiesto. Ni el núcleo ni el addon tienen '
        'cambios: el plugin hereda sus modelos, vistas y reportes. La **Tabla 2** cuantifica lo que '
        'cada capa agregó a la base de datos.'))
    figura(documento, 'figura1_arquitectura.png',
           'Capas de la arquitectura: núcleo de Odoo, addon de terceros y plugin del equipo.')
    tabla(documento, 'Cambios en la base de datos al instalar el addon y el plugin.',
          ['Capa', 'Tablas nuevas', 'Columnas en tablas existentes', 'Otros cambios'],
          [['Addon de terceros', '29 (de 400 a 429)', '428 en total (de 4 079 a 4 507); por ejemplo 23 en '
            '`res_company` y 12 en `account_move`', 'Grupos y vistas propias'],
           ['Plugin del equipo', '2 (`l10n_pe_edi_unas_resumen` y su relación)', '5: forma de pago, dos '
            'series de notas y dos datos del conductor', '8 vistas heredadas o nuevas, 2 secuencias, '
            '4 campos restringidos, 1 índice único']],
          [3.2, 3.6, 5.2, 4],
          'Nota. Conteo con `information_schema` y `ir_model_data` en PostgreSQL. Al desinstalar el '
          'plugin, Odoo borra sus tablas, columnas y vistas.')

    documento.add_heading('4.3 Defectos del addon y correcciones del plugin', level=2)
    parrafo(documento, (
        'La **Tabla 3** reúne los defectos encontrados en el addon y la forma en que el plugin los '
        'corrige. El método que genera el XML en el addon también lo firma, por lo que el plugin deja '
        'que el addon termine, retira esa firma, corrige el documento y lo vuelve a firmar con el mismo '
        'firmador y el mismo certificado.'))
    tabla(documento, 'Defectos del addon (commit d9318da) y corrección en el plugin.',
          ['Defecto', 'Regla o efecto', 'Corrección por herencia'],
          [['XML en UTF-8 con tildes directas', 'Nubefact: 2335 «documento alterado»',
            'Bytes en ASCII con cabecera ISO-8859-1; la forma canónica no cambia'],
           ['`TaxTypeCode` «OTH» en exonerado, inafecto y exportación', 'Catálogo 05; Nubefact: 2377',
            '`VAT` para 9997, `FRE` para 9995, 9996 y 9998'],
           ['Forma de pago siempre «Contado»', 'R.S. 193-2020/SUNAT', 'Crédito con cuotas desde el plazo de pago'],
           ['La detracción no llega al XML', 'SPOT: operación 1001, leyenda 2006',
            'Une los dos módulos del addon: código, porcentaje, monto en soles y cuenta'],
           ['Sin retención en el monto pendiente', 'R.S. 037-2002/SUNAT',
            'Código 62 del Catálogo 53 y crédito por el monto neto'],
           ['Sin operaciones gratuitas', 'Catálogo 07, código 21', 'Valor referencial, precio tipo 02 y leyenda 1002'],
           ['Sin comunicación de baja ni resumen diario', 'Anulación de facturas y boletas',
            'Modelo nuevo con secuencia de Odoo y plazo de 7 días'],
           ['Notas con la serie de la factura', 'Correlativo por serie', 'Series propias para notas'],
           ['Secretos legibles por la interfaz de programación', 'Clave SOL y certificado',
            '`groups=`; lectura con `sudo()` tras verificar el permiso'],
           ['Facturador sin rol de contador no abre facturas', 'Permisos', 'Registros automáticos con `sudo()`'],
           ['Guía fuera del esquema y del formato GRE 2.0', 'Nubefact: 0306 y 3437', 'Estructura GRE 2.0']],
          [5, 4.5, 6.5])

    documento.add_heading('4.4 Validación de los comprobantes', level=2)
    parrafo(documento, (
        'La **Figura 2** muestra el flujo de emisión. La **Tabla 4** presenta los resultados en el OSE '
        'de demostración. En todos los documentos aceptados, el resumen que devolvió el OSE fue igual al '
        'que generó Odoo, lo que prueba que llegó exactamente el XML firmado. El caso 2b reproduce el XML '
        'del addon sin el plugin: es la misma factura exonerada del caso 2 y solo cambia el código del '
        'Catálogo 05, por lo que su rechazo y la aceptación del caso 2 aíslan el efecto de la corrección.'))
    figura(documento, 'figura2_flujo.png', 'Flujo de emisión de una factura con el plugin.')
    tabla(documento, 'Resultados en el OSE de demostración de Nubefact.',
          ['N.°', 'Documento', 'Lo que se prueba', 'Respuesta'],
          [['1', 'Factura F099-00000001', 'Gravada al contado', 'Aceptada (0)'],
           ['2b', 'Factura exonerada, sin el plugin', 'Código `OTH` del addon', 'Rechazada (2377)'],
           ['2', 'La misma factura, con el plugin', 'Código `VAT`', 'Aceptada (0)'],
           ['3', 'Factura inafecta', 'Código `FRE`', 'Aceptada (0)'],
           ['4', 'Factura a crédito', 'Dos cuotas', 'Aceptada (0)'],
           ['5', 'Factura con detracción', 'Operación 1001, S/ 141,60', 'Aceptada (0)'],
           ['6 y 11', 'Boletas con DNI', 'Tipo 03', 'Aceptadas (0)'],
           ['7 y 12', 'Notas de crédito', 'Tipo 07; serie propia FC98', 'Aceptadas (0)'],
           ['8', 'Factura F098-00000001', 'Hora de Lima', 'Aceptada (0)'],
           ['9', 'Factura con bonificación', 'Gratuita, código 21', 'Aceptada (0)'],
           ['10', 'Factura en dólares', 'Detracción en soles, S/ 531,00', 'Aceptada (0)'],
           ['13', 'Nota de débito FD98-00000001', 'Tipo 08', 'Aceptada (0)'],
           ['14', 'Comunicación de baja RA-20261203-1', 'Anulación de factura', 'Aceptada (0)'],
           ['15', 'Resumen diario RC-20261203-1', 'Anulación de boleta, estado 3', 'Aceptado (0)'],
           ['16', 'Guía de remisión T098-00000001', 'Formato GRE 2.0', 'Sin respuesta final (5000)']],
          [1.4, 5.2, 5.4, 4],
          'Nota. Validación en probar-xml.nubefact.com con la opción «Firmar» desactivada, 3 y 4 de '
          'diciembre de 2026. Los XML y sus resúmenes están en `docs/evidencia-plugin/` y '
          '`docs/VALIDACION.md` del repositorio.')
    parrafo(documento, (
        'La **Tabla 5** presenta el lote definitivo: 12 documentos emitidos en Odoo con el plugin y '
        'enviados al ambiente Beta de SUNAT, que devolvió para cada uno su constancia de recepción (CDR) '
        'con el código 0. De cada comprobante se conservan en el repositorio el XML firmado, la '
        'constancia y la representación impresa, con el mismo número y el mismo resumen criptográfico. '
        'El primer envío del resumen diario fue rechazado con el error 2992, porque SUNAT exige en cada '
        'línea la base y la tasa del IGV; tras corregirlo en el plugin, el reenvío fue aceptado. Los '
        'mismos 12 archivos, sin cambios, se validaron después en el OSE de demostración de Nubefact, '
        'que aceptó 11 y rechazó la factura con retención con el error 3262, porque el cliente de '
        'prueba tiene un RUC ficticio que no figura en el padrón de agentes de retención.'))
    tabla(documento, 'Lote definitivo emitido con el plugin: respuesta de SUNAT Beta y de Nubefact.',
          ['N.°', 'Documento', 'Caso', 'SUNAT Beta', 'Nubefact'],
          [['01', 'F010-00000001', 'Factura gravada al contado', '0', '0'],
           ['02', 'F010-00000002', 'Factura exonerada (9997, VAT)', '0', '0'],
           ['03', 'F010-00000003', 'Factura inafecta (9998, FRE)', '0', '0'],
           ['04', 'F010-00000004', 'Factura a crédito, una cuota a 30 días', '0', '0'],
           ['05', 'F010-00000005', 'Detracción 037, 12 %, S/ 141,60', '0', '0'],
           ['06', 'F010-00000006', 'Retención del IGV, 3 %, S/ 35,40; crédito por S/ 1 144,60', '0', '3262'],
           ['07', 'F010-00000007', 'Bonificación gratuita, código 21', '0', '0'],
           ['08', 'B010-00000001', 'Boleta a cliente con DNI', '0', '0'],
           ['09', 'FC10-00000001', 'Nota de crédito de F010-00000001', '0', '0'],
           ['10', 'FD10-00000001', 'Nota de débito de F010-00000001', '0', '0'],
           ['11', 'RA-20261204-1', 'Comunicación de baja de F010-00000003', '0', '0'],
           ['12', 'RC-20261204-1', 'Resumen diario que anula B010-00000001 (segundo envío)', '0', '0']],
          [1.2, 3.2, 7.4, 2.0, 2.2],
          'Nota. Envío desde Odoo al servicio Beta de SUNAT y validación en probar-xml.nubefact.com, '
          '4 de diciembre de 2026. 0 = aceptado; 3262 = el receptor no figura en el padrón de agentes de '
          'retención (RUC de prueba). XML, CDR, PDF y respuestas en `docs/evidencia-plugin/sunat-beta/lote3/`.')
    parrafo(documento, (
        'La **Figura 3** muestra la representación impresa de la primera factura aceptada por SUNAT '
        'Beta, con el código QR, el resumen criptográfico, la forma de pago y el importe en letras.'))
    figura(documento, 'figura3_pdf_F009.png',
           'Representación impresa de la factura F009-00000001, aceptada por SUNAT Beta.', ancho_cm=12.5)
    parrafo(documento, (
        'Las **Figuras 4 a 8** son capturas tomadas por el grupo en su propio despliegue y en el OSE '
        'de demostración. La Figura 4 muestra en Odoo la factura con retención aceptada por SUNAT '
        'Beta, con el mismo resumen criptográfico del XML; la Figura 5, el rechazo de ese mismo '
        'archivo en Nubefact por la regla del padrón; la Figura 6, la retención y el monto neto en la '
        'representación impresa; la Figura 7, la baja y el resumen diario aceptados con su ticket; y '
        'la Figura 8, la factura anulada ante SUNAT por la comunicación de baja.'))
    figura(documento, CAPTURAS / 'odoo-02-F010-00000006-sunat.png',
           'Pestaña SUNAT de la factura F010-00000006 en Odoo: aceptada por SUNAT Beta (CDR 0).',
           ancho_cm=15.5)
    figura(documento, CAPTURAS / 'nubefact-06-F010-00000006-rechazada-3262.png',
           'Respuesta de Nubefact al mismo XML de F010-00000006: error 3262 por el padrón de agentes '
           'de retención.', ancho_cm=14)
    figura(documento, CAPTURAS / 'odoo-03b-F010-00000006-pdf-retencion.png',
           'Retención del IGV, monto neto pendiente y cuota en la representación impresa de '
           'F010-00000006.', ancho_cm=12)
    figura(documento, CAPTURAS / 'odoo-04-bajas-y-resumenes.png',
           'Comunicación de baja y resumen diario aceptados por SUNAT Beta, con su ticket.',
           ancho_cm=15.5)
    figura(documento, CAPTURAS / 'odoo-05-F010-00000003-anulada.png',
           'Factura F010-00000003 anulada ante SUNAT con la comunicación de baja RA-20261204-1.',
           ancho_cm=15.5)

    documento.add_heading('4.5 Pruebas automáticas e integración continua', level=2)
    parrafo(documento, (
        'La **Tabla 6** resume las pruebas del plugin. Las pruebas de comprobantes generan y firman '
        'cada caso con un certificado creado en la propia prueba y verifican la firma de forma '
        'independiente del firmador del addon. La prueba de contrato falla si el autor del addon '
        'cambia los métodos, parámetros o la forma del XML de los que depende el plugin. GitHub Actions '
        'ejecuta todas las pruebas en cada cambio del repositorio.'))
    tabla(documento, 'Pruebas automáticas del plugin.',
          ['Grupo', 'Cantidad', 'Qué verifican'],
          [['Lógica del XML', '7', 'Catálogo 05, contado, crédito, detracción, guía, codificación y firma'],
           ['Comprobantes', '12', 'Firma, catálogos, cuotas, detracción, retención, gratuitas, notas, '
            'bajas, plazo, hora de Lima, permisos y secretos'],
           ['Contrato con el addon', '4', 'Métodos, campos, funciones y forma del XML del addon'],
           ['Total', '23', 'Sin fallas']],
          [4, 2.2, 9.8])

    documento.add_heading('4.6 Discusión', level=2)
    for texto in (
        'Los resultados confirman que el defecto de codificación no estaba en la firma, sino en la '
        'forma de escribir los bytes: al pasar a ASCII, el resumen no cambia y el OSE acepta el '
        'documento. Del mismo modo, el contraste entre los casos 2b y 2 muestra que el código del '
        'Catálogo 05 del addon no correspondía a lo que valida el OSE, y que la corrección en el plugin '
        'basta para obtener la aceptación sin tocar el código del autor.',
        'El diseño tiene un costo: el plugin depende de métodos internos del addon y firma dos veces '
        'cada documento. Lo primero se mitiga con la prueba de contrato, que avisa si el autor cambia '
        'esa interfaz; lo segundo cuesta milisegundos y la firma final es la única que queda en el XML. '
        'La alternativa, copiar el método completo del addon, duplicaría código ajeno y haría perder '
        'las correcciones del autor.',
        'Validar en un solo lugar no basta: el OSE de demostración aceptó un resumen diario que SUNAT '
        'Beta rechazó con el error 2992, porque SUNAT exige en cada línea la base y la tasa del IGV. '
        'Por eso cada documento se validó con cuatro criterios independientes, y el rechazo, su causa y '
        'su corrección se documentaron en lugar de ocultarse.',
        'El caso inverso ocurrió con la retención del IGV: SUNAT Beta aceptó la factura y Nubefact la '
        'rechazó con el error 3262, porque consulta el padrón de agentes de retención y el cliente de '
        'prueba tiene un RUC ficticio. La estructura del XML es correcta; lo que el plugin no puede '
        'comprobar por sí mismo es que la casilla «Es agente de retención» del cliente coincida con el '
        'padrón. No se repitió con un RUC real porque el trabajo usa solo datos de prueba; validar esa '
        'casilla contra el padrón queda como mejora.',
        'La guía de remisión pasó del rechazo por esquema y por regla de negocio a una respuesta de '
        'error del servidor de SUNAT, ajena al XML; por ello se presenta como validada en esquema y '
        'firma, pero sin aceptación final. Las demás limitaciones, como el paso a producción y la '
        'exclusión del emisor del régimen de retenciones, se documentan en el repositorio.',
    ):
        parrafo(documento, texto)


def conclusiones(documento):
    capitulo(documento, 'V. CONCLUSIONES')
    vinetas(documento, [
        'El despliegue de Odoo 18 con el addon se reproduce desde una copia limpia con un solo comando, '
        'con versiones fijas y sin claves por defecto.',
        'El análisis del addon identificó defectos reales frente a las reglas de SUNAT, confirmados con '
        'pruebas y con las respuestas del OSE.',
        'El plugin corrigió esos defectos por herencia, sin modificar el código de Odoo ni el del addon, '
        'lo que muestra en la práctica la extensión de un núcleo monolítico mediante plugins.',
        'Los comprobantes generados con el plugin, incluidas la comunicación de baja y el resumen '
        'diario, fueron aceptados por SUNAT Beta y por el OSE de demostración, con el mismo resumen '
        'criptográfico que muestra Odoo.',
        'Las pruebas automáticas, ejecutadas en integración continua, verifican las correcciones y '
        'detectan cambios en el addon que podrían anularlas.',
    ])


def recomendaciones(documento):
    capitulo(documento, 'VI. RECOMENDACIONES')
    vinetas(documento, [
        'Ejecutar `bash scripts/probar_plugin.sh` antes de actualizar el submódulo del addon.',
        'Proponer al autor del addon las correcciones del Catálogo 05 y de la codificación del XML.',
        'Probar el envío de la guía de remisión con credenciales reales de la interfaz de guías de SUNAT.',
        'Para producción, obtener un certificado de una entidad acreditada, usar la clave SOL de la '
        'empresa y cambiar el ambiente en los ajustes.',
    ])


def referencias(documento):
    capitulo(documento, 'VII. REFERENCIAS')
    entradas = [
        'Alvarado Ichpas, B. J., Herrera Isidro, F. A., Salazar Ramos, J. A., y Yanac Osorio, M. S. '
        '(2026). *Arquitectura plugin: facturación electrónica SUNAT en Odoo 18 con el addon '
        'l10n_pe_accounting_pro. Guía paso a paso con pruebas en SUNAT Beta y Nubefact* [Documento '
        'inédito, primer avance del Parcial 4]. Universidad Nacional Agraria de la Selva.',
        'Designweblp. (s. f.). *l10n_pe_accounting_pro* (Versión 18.0, commit d9318da) [Software]. '
        'GitHub. https://github.com/luissalvador1987/l10n_pe_accounting_pro',
        'Docker Inc. (2024). *Docker Compose overview*. https://docs.docker.com/compose/',
        'Odoo S.A. (2024). *Odoo 18.0 documentation: Developer*. '
        'https://www.odoo.com/documentation/18.0/developer.html',
        'Organization for the Advancement of Structured Information Standards. (2013). *Universal '
        'Business Language Version 2.1* (OASIS Standard). http://docs.oasis-open.org/ubl/os-UBL-2.1/',
        'Richards, M., y Ford, N. (2020). *Fundamentals of software architecture: An engineering '
        'approach*. O\'Reilly Media.',
        'Superintendencia Nacional de Aduanas y de Administración Tributaria. (2002). *Resolución de '
        'Superintendencia N.° 037-2002/SUNAT: Régimen de retenciones del IGV*.',
        'Superintendencia Nacional de Aduanas y de Administración Tributaria. (2004). *Resolución de '
        'Superintendencia N.° 183-2004/SUNAT: Sistema de Pago de Obligaciones Tributarias*.',
        'Superintendencia Nacional de Aduanas y de Administración Tributaria. (2017). *Anexo E de la '
        'Resolución de Superintendencia N.° 245-2017/SUNAT: Catálogos*. '
        'https://www.sunat.gob.pe/legislacion/superin/2017/anexoE-245-2017.pdf',
        'Superintendencia Nacional de Aduanas y de Administración Tributaria. (2020). *Resolución de '
        'Superintendencia N.° 000193-2020/SUNAT*.',
        'World Wide Web Consortium. (2001). *Canonical XML Version 1.0*. https://www.w3.org/TR/xml-c14n',
        'World Wide Web Consortium. (2008). *XML Signature syntax and processing* (2.ª ed.). '
        'https://www.w3.org/TR/xmldsig-core/',
    ]
    for entrada in entradas:
        p = documento.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(-1.27)
        p.paragraph_format.left_indent = Cm(1.27)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        # *cursiva* para títulos (APA 7)
        for indice, trozo in enumerate(entrada.split('*')):
            if trozo:
                p.add_run(trozo).italic = indice % 2 == 1


def anexos(documento):
    capitulo(documento, 'ANEXOS')
    documento.add_heading('Anexo A. Estructura del repositorio', level=2)
    tabla(documento, 'Carpetas principales del repositorio.',
          ['Ruta', 'Contenido'],
          [['`docker-compose.yml`, `.env.example`, `config/`', 'Despliegue y arranque'],
           ['`addons/l10n_pe_edi_unas/`', 'Plugin del equipo: modelos, vistas, reporte y pruebas'],
           ['`terceros/l10n_pe_accounting_pro/`', 'Addon de terceros (submódulo, commit d9318da)'],
           ['`scripts/`', 'Validador de XML, pruebas y scripts de evidencia'],
           ['`docs/`', 'Arquitectura, guía, validación, limitaciones, incidencias, evidencia e informe'],
           ['`.github/workflows/pruebas.yml`', 'Integración continua']],
          [7, 9])
    documento.add_heading('Anexo B. Despliegue en un equipo nuevo', level=2)
    codigo(documento, [
        'git clone --recurse-submodules https://github.com/larzyor/odoo-despliegue-unas.git',
        'cd odoo-despliegue-unas',
        'cp .env.example .env        # poner claves propias (12 caracteres o más)',
        'docker compose up -d',
        'docker compose logs -f odoo # esperar "HTTP service (werkzeug) running"',
        'bash scripts/probar_plugin.sh',
    ])
    documento.add_heading('Anexo C. Incidencias principales', level=2)
    tabla(documento, 'Incidencias principales del proyecto y su solución.',
          ['Incidencia', 'Causa', 'Solución'],
          [['Nubefact 2335', 'Tildes en UTF-8 en el XML del addon', 'XML en ASCII desde el plugin'],
           ['Nubefact 2377', 'Código `OTH` del Catálogo 05', 'Corrección del Catálogo 05'],
           ['Nubefact 1033', 'Número ya registrado en el OSE de demostración', 'Serie nueva'],
           ['Nubefact 0306 y 3437', 'Guía fuera del esquema y sin hora de emisión', 'Formato GRE 2.0'],
           ['SUNAT Beta 2992', 'Resumen diario sin base ni tasa del IGV por línea', 'Se agregan en el resumen'],
           ['Nubefact 3262', 'Cliente con retención que no está en el padrón (RUC de prueba)', 'Se documenta como limitación'],
           ['`$\'\\r\'` al ejecutar scripts', 'Saltos de línea CRLF en Windows', '`.gitattributes` con LF'],
           ['PDF sin estilos', 'wkhtmltopdf no hallaba los estilos dentro del contenedor', '`report.url`'],
           ['Empresa reemplazada por otra', 'Autocompletado de Odoo', 'Se desinstala `partner_autocomplete`']],
          [4, 6, 6],
          'Nota. La lista completa, con 40 incidencias, está en `docs/INCIDENCIAS.md`.')


def modo_actual(documento):
    """Marca el documento como de Word 2013 o posterior, para que no abra en "Modo de compatibilidad"."""
    ajustes = documento.settings.element
    compat = ajustes.find(qn('w:compat'))
    if compat is None:
        compat = OxmlElement('w:compat')
        ajustes.append(compat)
    for viejo in compat.findall(qn('w:compatSetting')):
        if viejo.get(qn('w:name')) == 'compatibilityMode':
            compat.remove(viejo)
    ajuste = OxmlElement('w:compatSetting')
    ajuste.set(qn('w:name'), 'compatibilityMode')
    ajuste.set(qn('w:uri'), 'http://schemas.microsoft.com/office/word')
    ajuste.set(qn('w:val'), '15')
    compat.append(ajuste)


def generar():
    documento = Document()
    configurar_estilos(documento)
    configurar_pagina(documento.sections[0])
    portada(documento)
    indices(documento)
    resumen(documento)
    introduccion(documento)
    revision_literatura(documento)
    materiales_metodos(documento)
    resultados(documento)
    conclusiones(documento)
    recomendaciones(documento)
    referencias(documento)
    anexos(documento)
    modo_actual(documento)
    documento.core_properties.title = TITULO.capitalize()
    documento.core_properties.author = 'Grupo de Arquitectura de Software - UNAS'
    documento.save(SALIDA)
    print('Informe:', SALIDA)


if __name__ == '__main__':
    generar()
