# -*- coding: utf-8 -*-
"""Figuras del informe (PNG a 200 ppp), dibujadas con Pillow; la Figura 3 sale del PDF real.

    python docs/informe/figuras.py
"""
from pathlib import Path

import fitz  # PyMuPDF
from PIL import Image, ImageDraw, ImageFont

AQUI = Path(__file__).resolve().parent
SALIDA = AQUI / 'figuras'
REPO = AQUI.parent.parent
FUENTES = Path('C:/Windows/Fonts')
NEGRO, GRIS, AZUL, VERDE, NARANJA = (0, 0, 0), (90, 90, 90), (31, 78, 121), (46, 111, 64), (166, 90, 16)


def fuente(tamano, negrita=False):
    nombre = 'timesbd.ttf' if negrita else 'times.ttf'
    for ruta in (FUENTES / nombre, Path('/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf')):
        if ruta.exists():
            return ImageFont.truetype(str(ruta), tamano)
    return ImageFont.load_default()


def caja(dibujo, x0, y0, x1, y1, titulo, lineas, color):
    dibujo.rectangle([x0, y0, x1, y1], outline=color, width=5, fill=(255, 255, 255))
    dibujo.rectangle([x0, y0, x1, y0 + 70], fill=color)
    dibujo.text(((x0 + x1) / 2, y0 + 35), titulo, fill='white', font=fuente(40, True), anchor='mm')
    y = y0 + 100
    for linea in lineas:
        dibujo.text((x0 + 30, y), linea, fill=NEGRO, font=fuente(34))
        y += 46


def flecha(dibujo, x0, y0, x1, y1, color=GRIS, texto=None):
    dibujo.line([x0, y0, x1, y1], fill=color, width=6)
    if y1 == y0:  # horizontal
        signo = 1 if x1 > x0 else -1
        dibujo.polygon([(x1, y1), (x1 - 26 * signo, y1 - 16), (x1 - 26 * signo, y1 + 16)], fill=color)
    else:
        signo = 1 if y1 > y0 else -1
        dibujo.polygon([(x1, y1), (x1 - 16, y1 - 26 * signo), (x1 + 16, y1 - 26 * signo)], fill=color)
    if texto:
        dibujo.text(((x0 + x1) / 2 + 24, (y0 + y1) / 2), texto, fill=color, font=fuente(30), anchor='lm')


def figura_arquitectura():
    imagen = Image.new('RGB', (2400, 1260), 'white')
    d = ImageDraw.Draw(imagen)
    caja(d, 60, 900, 1600, 1210, 'Núcleo de Odoo 18 (monolito: un proceso, una base, un ORM)', [
        'ORM, servidor web y PostgreSQL 16 (imagen odoo:18.0-20261124)',
        'account (facturación)   ·   l10n_pe (PCGE, IGV, RUC/DNI)',
        'l10n_latam_invoice_document   ·   account_debit_note   ·   código sin modificar'], GRIS)
    caja(d, 60, 480, 1600, 790, 'Addon de terceros (terceros/, submódulo en d9318da)', [
        'pe_edi_sunat: XML UBL 2.1, firma, envío SOAP, CDR, QR',
        'l10n_pe_accounting_pro: PLE, detracción, retención',
        'Código sin modificar: se referencia, no se copia'], AZUL)
    caja(d, 60, 60, 1600, 370, 'Plugin del equipo: l10n_pe_edi_unas (addons/)', [
        '_inherit y super(): corrige y completa el XML y vuelve a firmar',
        'Herencia de vistas y del reporte QWeb; modelo nuevo de bajas',
        '23 pruebas automáticas y prueba de contrato con el addon'], VERDE)
    flecha(d, 830, 900, 830, 790, texto='depends')
    flecha(d, 830, 480, 830, 370, texto='depends')
    caja(d, 1860, 420, 2340, 790, 'OSE / SUNAT', [
        'Nubefact OSE-demo', 'SUNAT Beta', 'Responden con el CDR'], NARANJA)
    flecha(d, 1600, 215, 1720, 215, NARANJA)
    d.line([1720, 215, 1720, 600], fill=NARANJA, width=6)
    flecha(d, 1720, 600, 1860, 600, NARANJA)
    d.text((1745, 330), 'XML', fill=NARANJA, font=fuente(32), anchor='lm')
    d.text((1745, 372), 'firmado', fill=NARANJA, font=fuente(32), anchor='lm')
    imagen.save(SALIDA / 'figura1_arquitectura.png', dpi=(200, 200))


def figura_flujo():
    pasos = [
        ('1. Usuario', ['Confirma la factura', '(número F009-…)'], GRIS),
        ('2. Addon', ['Genera el XML UBL 2.1', 'y lo firma (super())'], AZUL),
        ('3. Plugin', ['Catálogo 05, cuotas,', 'detracción, retención,', 'gratuitas, hora de Lima'], VERDE),
        ('4. Plugin', ['Firma de nuevo y escribe', 'en ASCII (ISO-8859-1);', 'hash y QR nuevos'], VERDE),
        ('5. Addon', ['Envía por SOAP', '(sendBill) con la', 'clave SOL (sudo())'], AZUL),
        ('6. SUNAT / OSE', ['Devuelve el CDR:', 'código 0 = aceptado'], NARANJA),
    ]
    imagen = Image.new('RGB', (2400, 860), 'white')
    d = ImageDraw.Draw(imagen)
    ancho, alto, separacion, salto = 680, 290, 120, 140
    for indice, (titulo, lineas, color) in enumerate(pasos):
        fila, columna = divmod(indice, 3)
        if fila == 1:
            columna = 2 - columna  # la segunda fila va de derecha a izquierda
        x0 = 60 + columna * (ancho + separacion)
        y0 = 60 + fila * (alto + salto)
        caja(d, x0, y0, x0 + ancho, y0 + alto, titulo, lineas, color)
    medio_1, medio_2 = 60 + alto // 2, 60 + alto + salto + alto // 2
    flecha(d, 740, medio_1, 860, medio_1)
    flecha(d, 1540, medio_1, 1660, medio_1)
    flecha(d, 2000, 60 + alto, 2000, 60 + alto + salto)
    flecha(d, 1660, medio_2, 1540, medio_2)
    flecha(d, 860, medio_2, 740, medio_2)
    imagen.save(SALIDA / 'figura2_flujo.png', dpi=(200, 200))


def figura_pdf():
    pdf = REPO / 'docs' / 'evidencia-plugin' / 'sunat-beta' / 'F009-00000001.pdf'
    pagina = fitz.open(pdf)[0]
    pixeles = pagina.get_pixmap(dpi=170)
    imagen = Image.frombytes('RGB', (pixeles.width, pixeles.height), pixeles.samples)
    # Hasta el pie de página: la parte superior con emisor, cliente, QR, líneas y totales.
    imagen = imagen.crop((0, 0, imagen.width, int(imagen.height * 0.78)))
    marco = Image.new('RGB', (imagen.width + 8, imagen.height + 8), (120, 120, 120))
    marco.paste(imagen, (4, 4))
    marco.save(SALIDA / 'figura3_pdf_F009.png', dpi=(200, 200))


if __name__ == '__main__':
    SALIDA.mkdir(exist_ok=True)
    figura_arquitectura()
    figura_flujo()
    figura_pdf()
    print('Figuras en', SALIDA)
