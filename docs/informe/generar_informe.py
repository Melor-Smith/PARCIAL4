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
    campo(p, 'TOC \\o "1-2" \\h \\z \\u', 'Índice: abrir en Word y actualizar campos (F9).')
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
        "En el Parcial 4 del curso de Arquitectura de Software teníamos que integrar el addon de "
        "facturación electrónica `l10n_pe_accounting_pro` a nuestro despliegue de Odoo 18 con Docker, "
        "siguiendo una arquitectura de plugins: extender Odoo con módulos, sin cambiar su código ni el "
        "del addon. Al revisar el addon y probar sus comprobantes encontramos fallas frente a las reglas "
        "de la Superintendencia Nacional de Aduanas y de Administración Tributaria (SUNAT): el documento "
        "en lenguaje de marcado extensible (XML) salía con tildes que el validador rechazaba, usaba un "
        "código equivocado del Catálogo 05 y no traía venta al crédito, detracción, retención ni "
        "anulaciones. En lugar de editar el addon, escribimos un módulo propio, `l10n_pe_edi_unas`, que "
        "lo extiende por herencia. Cada comprobante lo revisamos con el operador de servicios "
        "electrónicos (OSE) de demostración de Nubefact, el esquema del lenguaje universal de negocios "
        "(UBL) 2.1, la firma digital y el ambiente Beta de SUNAT. En las pruebas, el OSE aceptó 15 "
        "documentos con el mismo resumen criptográfico que muestra Odoo. En el lote final, los 12 "
        "documentos emitidos con el plugin recibieron la constancia de SUNAT Beta; Nubefact aceptó 11 y "
        "rechazó la factura con retención porque nuestro cliente de prueba no está en el padrón de "
        "agentes de retención. Además, 23 pruebas automáticas revisan las correcciones en cada cambio "
        "del repositorio. Concluimos que un plugin permite corregir y ampliar un módulo de terceros sin "
        "tocar su código, siempre que se verifique contra validadores reales."))
    parrafo(documento, '**Palabras clave:** comprobante de pago, firma digital, herencia de módulos, '
                       'operador de servicios electrónicos, UBL 2.1.', sangria=False)


def introduccion(documento):
    capitulo(documento, 'I. INTRODUCCIÓN', primera=True)
    for texto in (
        "Para emitir comprobantes electrónicos en el Perú, una empresa necesita un sistema que genere "
        "cada documento en el formato XML (lenguaje de marcado extensible) que pide la Superintendencia "
        "Nacional de Aduanas y de Administración Tributaria (SUNAT), lo firme y lo envíe para su "
        "validación. Odoo es un sistema de gestión de código abierto con un núcleo monolítico: un solo "
        "proceso y una sola base de datos. Aun así, casi todo lo que hace Odoo viene en módulos que se "
        "instalan sobre ese núcleo. La edición comunitaria no trae completa la facturación electrónica "
        "peruana, así que se usan módulos de terceros como el addon `l10n_pe_accounting_pro`, cuyo "
        "código no controlamos.",
        "El problema que nos tocó resolver fue cómo agregar ese módulo ajeno a nuestro despliegue de "
        "Odoo 18 y, cuando no cumple alguna regla tributaria, cómo corregirlo sin cambiar su código ni "
        "el de Odoo. Editar el código ajeno arregla el síntoma, pero la corrección se pierde en la "
        "siguiente actualización del autor y ya no se distingue qué es nuestro y qué es suyo.",
        "Este informe presenta la versión final del trabajo. En un primer avance, Salazar Ramos instaló "
        "el addon, configuró los permisos y un certificado de prueba, y consiguió que la factura "
        "F001-00000008 fuera aceptada por SUNAT Beta y por el validador de Nubefact. Para eso tuvo que "
        "cambiar una línea del código del addon, y dejó anotadas varias limitaciones: el código del "
        "Catálogo 05, la venta al crédito, la detracción y las bajas. En esta versión partimos de ese "
        "avance y resolvimos esas limitaciones con un plugin propio, sin tocar el addon. El primer "
        "avance se conserva en `docs/v1/` del repositorio.",
        "Elegimos este caso porque nos dejó ver en la práctica para qué sirve una arquitectura de "
        "plugins: el addon queda tal como lo publicó su autor y nuestras correcciones van en un módulo "
        "aparte, con sus propias pruebas. Tampoco nos bastó con que Odoo dijera que todo estaba bien; "
        "cada comprobante lo mandamos a SUNAT Beta y a Nubefact para ver qué respondían.",
        "Es un caso de ejemplo, pero con validación técnica real. La empresa es de demostración y los "
        "comprobantes se validaron en el ambiente Beta de SUNAT y en el operador de servicios "
        "electrónicos (OSE) de demostración de Nubefact, así que no tienen efecto tributario. Probamos "
        "facturas, boletas, notas de crédito y de débito, la comunicación de baja, el resumen diario y la "
        "guía de remisión. Pasar a producción necesita los datos legales de una empresa real, y eso quedó "
        "fuera de nuestro alcance.",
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
    documento.add_heading('2.1 Arquitectura de plugins y módulos de Odoo', level=2)
    parrafo(documento, (
        "Richards y Ford (2020) llaman arquitectura de microkernel, o de plugins, a un sistema con un "
        "núcleo pequeño al que se le agregan componentes independientes, que se pueden poner o quitar "
        "sin tocar el núcleo. Odoo funciona así aunque se despliegue como un solo proceso: cada módulo "
        "es una carpeta con un archivo `__manifest__.py` que declara sus dependencias (`depends`), y "
        "puede crear modelos nuevos (`_name`), extender los que ya existen (`_inherit`), sobrescribir un "
        "método llamando al original con `super()` y heredar vistas y reportes (Odoo S.A., 2024). El "
        "addon `l10n_pe_accounting_pro` (Designweblp, s. f.) es uno de esos módulos."))
    documento.add_heading('2.2 Reglas de SUNAT que aplica el plugin', level=2)
    parrafo(documento, (
        "SUNAT usa el lenguaje universal de negocios (UBL, por sus siglas en inglés) versión 2.1 "
        "(Organization for the Advancement of Structured Information Standards [OASIS], 2013) y le suma "
        "sus catálogos; en el Catálogo 05, el exonerado (9997) se declara con `VAT` y el inafecto (9998) "
        "con `FRE` (Superintendencia Nacional de Aduanas y de Administración Tributaria [SUNAT], 2017). "
        "Cada comprobante lleva una firma XML (XMLDSig) cuyo resumen (`DigestValue`) se calcula sobre la "
        "forma canónica del documento (World Wide Web Consortium [W3C], 2001, 2008). La factura debe "
        "indicar si la venta es al contado o al crédito, con sus cuotas (SUNAT, 2020); las operaciones "
        "con detracción llevan el código, el porcentaje, el monto y la cuenta del Banco de la Nación "
        "(SUNAT, 2004); y si el cliente es agente de retención del impuesto general a las ventas (IGV), "
        "retiene el 3 % de las operaciones mayores a S/ 700 (SUNAT, 2002)."))


def materiales_metodos(documento):
    capitulo(documento, 'III. MATERIALES Y MÉTODOS')
    documento.add_heading('3.1 Lugar de ejecución', level=2)
    parrafo(documento, (
        "El trabajo se hizo como parte del curso de Arquitectura de Software de la UNAS, en Tingo María "
        "(Huánuco), en las computadoras personales de los integrantes. La validación se hizo en servicios "
        "remotos: el ambiente Beta de SUNAT y el OSE de demostración de Nubefact."))
    documento.add_heading('3.2 Material y métodos', level=2)
    documento.add_heading('3.2.1 Materiales y equipos', level=3)
    parrafo(documento, (
        "Usamos una computadora con Windows 11 y Docker Desktop 29.8.2, con Docker Compose (Docker Inc., "
        "2024); Odoo 18 (imagen `odoo:18.0-20261124`) y PostgreSQL 16 (imagen `postgres:16.16`); el addon `l10n_pe_accounting_pro` en el commit "
        "`d9318da`, agregado como submódulo de Git; Python 3.12 para el modo desde código fuente; un "
        "certificado autofirmado RSA de 2048 bits para el ambiente Beta; el sitio "
        "probar-xml.nubefact.com; los esquemas XSD de UBL 2.1 publicados por OASIS; y GitHub con GitHub "
        "Actions para el control de versiones y la integración continua."))
    documento.add_heading('3.2.2 Metodología', level=3)
    pasos = [
        ('Despliegue reproducible (objetivo específico 1).',
         "Dejamos todo el despliegue en un archivo `docker-compose.yml` con versiones fijas, claves "
         "obligatorias en un archivo `.env` y un script de arranque que crea la base con la localización "
         "peruana e instala los módulos. Para comprobar que se podía reproducir, levantamos una copia "
         "limpia del repositorio en un proyecto aparte."),
        ('Análisis del addon (objetivo específico 2).',
         "Leímos el código del addon comparándolo con los catálogos y resoluciones de SUNAT. No dimos "
         "ningún hallazgo por bueno solo por leer el código: cada uno lo confirmamos con una prueba o con "
         "la respuesta del OSE."),
        ('Desarrollo del plugin (objetivo específico 3).',
         "Creamos el módulo `l10n_pe_edi_unas`. Depende de los dos módulos del addon y los extiende por "
         "herencia, sin copiar ni cambiar su código."),
        ('Validación (objetivo específico 4).',
         "Cada XML pasó por cuatro filtros: el OSE de demostración de Nubefact, con la opción «Firmar» "
         "desactivada para que revise nuestra propia firma; el esquema XSD de UBL 2.1; la verificación de "
         "la firma XMLDSig; y el ambiente Beta de SUNAT. Además, revisamos que el resumen que devuelve el "
         "OSE fuera el mismo que muestra Odoo."),
        ('Pruebas automáticas (objetivo específico 5).',
         "Escribimos pruebas de Odoo que generan, firman y verifican comprobantes en una base temporal, "
         "y un flujo de GitHub Actions que las corre cada vez que cambia el repositorio."),
    ]
    for titulo, texto in pasos:
        parrafo(documento, '**%s** %s' % (titulo, texto))


def resultados(documento):
    capitulo(documento, 'IV. RESULTADOS Y DISCUSIÓN')

    documento.add_heading('4.1 Despliegue reproducible', level=2)
    parrafo(documento, (
        "La **Tabla 1** resume cómo quedó el despliegue. Con un solo comando, `docker compose up -d`, se "
        "crea la base peruana y se instala el plugin, que a su vez trae al addon por sus dependencias. Lo "
        "probamos desde una copia limpia del repositorio, en un proyecto aparte, y las pruebas "
        "automáticas también pasaron ahí."))
    tabla(documento, 'Componentes del despliegue.',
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
        "La **Figura 1** muestra las tres capas: el núcleo de Odoo, el addon de terceros y nuestro "
        "plugin, unidas por la clave `depends` de cada manifiesto. Ni el núcleo ni el addon tienen "
        "cambios; el plugin hereda sus modelos, vistas y reportes. En la **Tabla 2** contamos lo que cada "
        "capa agregó a la base de datos."))
    figura(documento, 'figura1_arquitectura.png',
           'Capas de la arquitectura.')
    tabla(documento, 'Cambios en la base de datos.',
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
        "En la **Tabla 3** están los defectos que encontramos en el addon y cómo los corrige el plugin. "
        "Aquí hubo una complicación: en el addon, el mismo método que genera el XML también lo firma. Por "
        "eso el plugin deja que el addon termine, le quita esa firma, corrige el documento y lo vuelve a "
        "firmar con el mismo firmador y el mismo certificado."))
    tabla(documento, 'Defectos del addon y su corrección.',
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
        "La **Figura 2** muestra el flujo de emisión y la **Tabla 4**, lo que respondió el OSE de "
        "demostración durante las pruebas. En todos los documentos aceptados, el resumen que devolvió el "
        "OSE fue igual al que generó Odoo; es decir, llegó exactamente el XML que firmamos. El caso 2b es "
        "el XML del addon sin el plugin: es la misma factura exonerada del caso 2 y solo cambia el código "
        "del Catálogo 05. Que el 2b se rechace y el 2 se acepte muestra que la diferencia la hace esa "
        "corrección."))
    figura(documento, 'figura2_flujo.png', 'Flujo de emisión de una factura.')
    tabla(documento, 'Pruebas en el OSE de Nubefact.',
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
        "La **Tabla 5** es el lote final: 12 documentos emitidos en Odoo con el plugin y enviados al "
        "ambiente Beta de SUNAT, que devolvió para cada uno su constancia de recepción (CDR) con el "
        "código 0. De cada comprobante guardamos en el repositorio el XML firmado, la constancia y el "
        "PDF, con el mismo número y el mismo resumen. No todo salió a la primera: SUNAT rechazó el primer "
        "envío del resumen diario con el error 2992, porque pide en cada línea la base y la tasa del IGV. "
        "Lo corregimos en el plugin y el segundo envío fue aceptado. Después subimos esos mismos 12 "
        "archivos, sin cambios, a Nubefact: aceptó 11 y rechazó la factura con retención con el error "
        "3262, porque nuestro cliente de prueba tiene un RUC ficticio que no está en el padrón de "
        "agentes de retención."))
    tabla(documento, 'Lote final en SUNAT Beta y Nubefact.',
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
        "La **Figura 3** es el PDF de la primera factura que aceptó SUNAT Beta, con el código QR, el "
        "resumen, la forma de pago y el importe en letras."))
    figura(documento, 'figura3_pdf_F009.png',
           'PDF de la factura F009-00000001.', ancho_cm=12.5)
    parrafo(documento, (
        "Las **Figuras 4 a 8** son capturas que tomamos en nuestro despliegue y en el OSE de "
        "demostración. En la **Figura 4** se ve en Odoo la factura con retención aceptada por SUNAT Beta, "
        "con el mismo resumen del XML, y en la **Figura 5**, el rechazo de ese mismo archivo en Nubefact. "
        "La **Figura 6** muestra la retención y el monto neto en el PDF; la **Figura 7**, la baja y el "
        "resumen diario aceptados con su ticket; y la **Figura 8**, la factura anulada ante SUNAT con la "
        "comunicación de baja."))
    figura(documento, CAPTURAS / 'odoo-02-F010-00000006-sunat.png',
           'Factura F010-00000006 aceptada por SUNAT Beta.',
           ancho_cm=15.5)
    figura(documento, CAPTURAS / 'nubefact-06-F010-00000006-rechazada-3262.png',
           'Rechazo 3262 de F010-00000006 en Nubefact.', ancho_cm=14)
    figura(documento, CAPTURAS / 'odoo-03b-F010-00000006-pdf-retencion.png',
           'Retención en el PDF de F010-00000006.', ancho_cm=12)
    figura(documento, CAPTURAS / 'odoo-04-bajas-y-resumenes.png',
           'Baja y resumen diario aceptados.',
           ancho_cm=15.5)
    figura(documento, CAPTURAS / 'odoo-05-F010-00000003-anulada.png',
           'Factura F010-00000003 anulada.',
           ancho_cm=15.5)

    documento.add_heading('4.5 Pruebas automáticas e integración continua', level=2)
    parrafo(documento, (
        "La **Tabla 6** resume las pruebas del plugin. Las de comprobantes generan y firman cada caso con "
        "un certificado creado dentro de la misma prueba, y verifican la firma por su cuenta, sin usar el "
        "firmador del addon. La prueba de contrato falla si el autor del addon cambia los métodos, los "
        "parámetros o la forma del XML de los que depende el plugin. Para comprobar que las pruebas de "
        "verdad detectan errores, cambiamos a propósito el código 9997 por `OTH`, y fallaron justo las "
        "dos pruebas del Catálogo 05. GitHub Actions corre todas las pruebas en cada cambio del "
        "repositorio."))
    tabla(documento, 'Pruebas automáticas.',
          ['Grupo', 'Cantidad', 'Qué verifican'],
          [['Lógica del XML', '7', 'Catálogo 05, contado, crédito, detracción, guía, codificación y firma'],
           ['Comprobantes', '12', 'Firma, catálogos, cuotas, detracción, retención, gratuitas, notas, '
            'bajas, plazo, hora de Lima, permisos y secretos'],
           ['Contrato con el addon', '4', 'Métodos, campos, funciones y forma del XML del addon'],
           ['Total', '23', 'Sin fallas']],
          [4, 2.2, 9.8])

    documento.add_heading('4.6 Discusión', level=2)
    for texto in (
        "El error 2335 no venía de la firma, sino de cómo se escribían los bytes. El primer avance del "
        "grupo (Alvarado Ichpas et al., 2026) ya lo había aislado con cinco archivos de prueba que "
        "cambiaban una sola cosa a la vez: el rechazo aparecía solo cuando el XML llevaba tildes escritas "
        "directamente. Al escribir el XML en ASCII el resumen no cambia y el OSE lo acepta; la diferencia "
        "es que ahora lo hace el plugin, sin tocar el addon. Del mismo modo, comparar los casos 2b y 2 "
        "muestra que el código del Catálogo 05 del addon no era el que valida el OSE, y que basta "
        "corregirlo en el plugin.",
        "Esta forma de trabajar tiene un costo. El plugin depende de métodos internos del addon y firma "
        "dos veces cada documento. Para lo primero está la prueba de contrato, que avisa si el autor "
        "cambia esos métodos; lo segundo cuesta milisegundos y la única firma que queda en el XML es la "
        "última. La otra opción, copiar el método completo del addon, nos habría dejado con código ajeno "
        "duplicado y sin las correcciones futuras del autor.",
        "También vimos que validar en un solo lugar no basta. Nubefact aceptó un resumen diario que SUNAT "
        "Beta rechazó con el error 2992, porque SUNAT exige en cada línea la base y la tasa del IGV. Por "
        "eso usamos cuatro criterios, y el rechazo, su causa y la corrección quedaron documentados en el "
        "repositorio.",
        "Con la retención pasó al revés: SUNAT Beta aceptó la factura y Nubefact la rechazó con el error "
        "3262, porque consulta el padrón de agentes de retención y nuestro cliente de prueba tiene un RUC "
        "ficticio. El XML está bien armado; lo que el plugin no puede comprobar por sí solo es que la "
        "casilla «Es agente de retención» del cliente coincida con el padrón. No lo repetimos con un RUC "
        "real porque en este trabajo usamos solo datos de prueba. Validar esa casilla contra el padrón "
        "queda como mejora.",
        "La guía de remisión no la pudimos cerrar. Primero fallaba por el esquema y por reglas de "
        "negocio; después de corregirla, la respuesta pasó a ser un error del servidor de SUNAT (5000), "
        "que no depende del XML. Por eso la presentamos como validada en esquema y firma, pero sin "
        "aceptación final. Otras limitaciones, como el paso a producción o que no se considera si el "
        "emisor está excluido del régimen de retenciones, están documentadas en el repositorio.",
    ):
        parrafo(documento, texto)


def conclusiones(documento):
    capitulo(documento, 'V. CONCLUSIONES')
    vinetas(documento, [
        "El despliegue de Odoo 18 con el addon se levanta desde una copia limpia con un solo comando, "
        "con versiones fijas y sin claves por defecto.",
        "Al comparar el addon con las reglas de SUNAT encontramos defectos reales, y cada uno lo "
        "confirmamos con pruebas o con la respuesta del OSE.",
        "El plugin corrigió esos defectos por herencia, sin cambiar el código de Odoo ni el del addon; "
        "eso es, en la práctica, extender un núcleo monolítico con plugins.",
        "Los comprobantes generados con el plugin, incluidas la comunicación de baja y el resumen "
        "diario, fueron aceptados por SUNAT Beta con el mismo resumen criptográfico que muestra Odoo. En "
        "Nubefact solo se rechazó la factura con retención, por una regla que depende de los datos del "
        "cliente y no del XML.",
        "Las pruebas automáticas revisan las correcciones en cada cambio del repositorio y avisan si una "
        "actualización del addon las rompe.",
    ])


def recomendaciones(documento):
    capitulo(documento, 'VI. RECOMENDACIONES')
    vinetas(documento, [
        "Correr `bash scripts/probar_plugin.sh` antes de actualizar el submódulo del addon.",
        "Proponer al autor del addon las correcciones del Catálogo 05 y de la codificación del XML, para "
        "que no dependan solo de nuestro plugin.",
        "Marcar a un cliente como agente de retención solo después de revisar que figure en el padrón de "
        "SUNAT.",
        "Probar el envío de la guía de remisión con credenciales reales de la interfaz de guías de SUNAT.",
        "Para pasar a producción, conseguir un certificado de una entidad acreditada, usar la clave SOL "
        "de la empresa y cambiar el ambiente en los ajustes.",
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
    tabla(documento, 'Carpetas del repositorio.',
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
    tabla(documento, 'Incidencias principales.',
          ['Incidencia', 'Causa', 'Solución'],
          [['Nubefact 2335', 'Tildes en UTF-8 en el XML del addon', 'XML en ASCII desde el plugin'],
           ['Nubefact 2377', 'Código `OTH` del Catálogo 05', 'Corrección del Catálogo 05'],
           ['Nubefact 1033', 'Número ya registrado en el OSE de demostración', 'Serie nueva'],
           ['Nubefact 0306 y 3437', 'Guía fuera del esquema y sin hora de emisión', 'Formato GRE 2.0'],
           ['SUNAT Beta 2992', 'Resumen diario sin base ni tasa del IGV por línea', 'Se agregan en el resumen'],
           ['Nubefact 3262', 'Cliente con retención que no está en el padrón (RUC de prueba)', 'Se documenta como limitación'],
           ['Pruebas fallaban de noche', 'La secuencia de bajas usaba la fecha UTC', 'Se le pasa la fecha de Lima'],
           ['`$\'\\r\'` al ejecutar scripts', 'Saltos de línea CRLF en Windows', '`.gitattributes` con LF'],
           ['PDF sin estilos', 'wkhtmltopdf no hallaba los estilos dentro del contenedor', '`report.url`'],
           ['Empresa reemplazada por otra', 'Autocompletado de Odoo', 'Se desinstala `partner_autocomplete`']],
          [4, 6, 6],
          'Nota. La lista completa, con 41 incidencias, está en `docs/INCIDENCIAS.md`.')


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
