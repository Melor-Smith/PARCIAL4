# -*- coding: utf-8 -*-
"""Pruebas unitarias de tools/ubl_sunat.py sobre un XML mínimo (sin base de datos)."""
from datetime import date

from lxml import etree

from odoo.tests import BaseCase, tagged

from ..tools import ubl_sunat

CAC = ubl_sunat.CAC
CBC = ubl_sunat.CBC

XML_BASE = """<?xml version="1.0" encoding="UTF-8"?>
<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
 xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
 xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
 xmlns:ds="http://www.w3.org/2000/09/xmldsig#"
 xmlns:ext="urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2"><ext:UBLExtensions><ext:UBLExtension><ext:ExtensionContent><ds:Signature Id="SignSUNAT"/></ext:ExtensionContent></ext:UBLExtension></ext:UBLExtensions><cbc:ID>F001-00000001</cbc:ID><cbc:InvoiceTypeCode listID="0101">01</cbc:InvoiceTypeCode><cbc:Note languageLocaleID="1000">MIL CIENTO OCHENTA CON 00/100 SOLES</cbc:Note><cbc:DocumentCurrencyCode>PEN</cbc:DocumentCurrencyCode><cac:AccountingCustomerParty><cbc:CustomerAssignedAccountID>x</cbc:CustomerAssignedAccountID></cac:AccountingCustomerParty><cac:PaymentTerms><cbc:ID>FormaPago</cbc:ID><cbc:PaymentMeansID>Contado</cbc:PaymentMeansID></cac:PaymentTerms><cac:TaxTotal><cac:TaxSubtotal><cac:TaxCategory><cac:TaxScheme><cbc:ID>9997</cbc:ID><cbc:Name>EXO</cbc:Name><cbc:TaxTypeCode>OTH</cbc:TaxTypeCode></cac:TaxScheme></cac:TaxCategory></cac:TaxSubtotal><cac:TaxSubtotal><cac:TaxCategory><cac:TaxScheme><cbc:ID>9998</cbc:ID><cbc:Name>INA</cbc:Name><cbc:TaxTypeCode>OTH</cbc:TaxTypeCode></cac:TaxScheme></cac:TaxCategory></cac:TaxSubtotal><cac:TaxSubtotal><cac:TaxCategory><cac:TaxScheme><cbc:ID>1000</cbc:ID><cbc:Name>IGV</cbc:Name><cbc:TaxTypeCode>VAT</cbc:TaxTypeCode></cac:TaxScheme></cac:TaxCategory></cac:TaxSubtotal></cac:TaxTotal><cac:InvoiceLine><cbc:ID>1</cbc:ID><cac:Item><cbc:Description>Instalación en Huánuco, N° 5</cbc:Description></cac:Item></cac:InvoiceLine></Invoice>"""


def _raiz():
    return ubl_sunat.leer(XML_BASE.encode('utf-8'))


def _hijos(root):
    """Etiquetas de los hijos directos, sin espacio de nombres."""
    return [etree.QName(hijo).localname for hijo in root]


@tagged('post_install', '-at_install', 'l10n_pe_edi_unas')
class TestUblSunat(BaseCase):

    def test_quitar_firma_deja_extension_vacia(self):
        root = ubl_sunat.quitar_firma(_raiz())
        contenido = root.find('.//{%s}ExtensionContent' % ubl_sunat.EXT)
        self.assertEqual(len(contenido), 0)

    def test_catalogo_05(self):
        root = _raiz()
        self.assertEqual(ubl_sunat.corregir_catalogo_05(root), 2)
        tipos = {esquema.findtext('{%s}ID' % CBC): esquema.findtext('{%s}TaxTypeCode' % CBC)
                 for esquema in root.iter('{%s}TaxScheme' % CAC)}
        self.assertEqual(tipos, {'9997': 'VAT', '9998': 'FRE', '1000': 'VAT'})
        # Idempotente: una segunda pasada no cambia nada.
        self.assertEqual(ubl_sunat.corregir_catalogo_05(root), 0)

    def test_contado(self):
        root = ubl_sunat.aplicar_forma_pago(_raiz(), 'PEN', [])
        terminos = root.findall('{%s}PaymentTerms' % CAC)
        self.assertEqual(len(terminos), 1)
        self.assertEqual(terminos[0].findtext('{%s}PaymentMeansID' % CBC), 'Contado')

    def test_credito_con_cuotas(self):
        cuotas = [(date(2027, 1, 2), 590.0), (date(2027, 2, 1), 590.0)]
        root = ubl_sunat.aplicar_forma_pago(_raiz(), 'PEN', cuotas)
        terminos = root.findall('{%s}PaymentTerms' % CAC)
        self.assertEqual([t.findtext('{%s}PaymentMeansID' % CBC) for t in terminos],
                         ['Credito', 'Cuota001', 'Cuota002'])
        self.assertEqual(terminos[0].findtext('{%s}Amount' % CBC), '1180.00')
        self.assertEqual(terminos[0].find('{%s}Amount' % CBC).get('currencyID'), 'PEN')
        self.assertEqual(terminos[2].findtext('{%s}PaymentDueDate' % CBC), '2027-02-01')
        # Mismo lugar que el del addon (orden del esquema UBL) y con los prefijos del documento.
        self.assertEqual(_hijos(root)[5:9],
                         ['AccountingCustomerParty', 'PaymentTerms', 'PaymentTerms', 'PaymentTerms'])
        self.assertNotIn(b'ns0:', etree.tostring(root))

    def test_detraccion(self):
        root = _raiz()
        detraccion = {'codigo': '037', 'porcentaje': 12.0, 'importe_pen': 141.6, 'cuenta': '00-031-123456'}
        ubl_sunat.marcar_detraccion(root)
        ubl_sunat.aplicar_forma_pago(root, 'PEN', [(date(2027, 1, 2), 1038.4)], detraccion)

        self.assertEqual(root.find('{%s}InvoiceTypeCode' % CBC).get('listID'), '1001')
        leyendas = {n.get('languageLocaleID'): n.text for n in root.findall('{%s}Note' % CBC)}
        self.assertEqual(leyendas['2006'], 'Operación sujeta a detracción')
        self.assertEqual(_hijos(root)[3:5], ['Note', 'Note'])

        self.assertEqual(_hijos(root)[7:12],
                         ['PaymentMeans', 'PaymentTerms', 'PaymentTerms', 'PaymentTerms', 'TaxTotal'])
        medio = root.find('{%s}PaymentMeans' % CAC)
        self.assertEqual(medio.findtext('{%s}PaymentMeansCode' % CBC), '001')
        self.assertEqual(medio.findtext('{%s}PayeeFinancialAccount/{%s}ID' % (CAC, CBC)), '00-031-123456')
        spot, credito, cuota = root.findall('{%s}PaymentTerms' % CAC)
        self.assertEqual(spot.findtext('{%s}PaymentMeansID' % CBC), '037')
        self.assertEqual(spot.findtext('{%s}PaymentPercent' % CBC), '12.00')
        self.assertEqual(spot.findtext('{%s}Amount' % CBC), '141.60')
        self.assertEqual(credito.findtext('{%s}Amount' % CBC), '1038.40')
        self.assertEqual(cuota.findtext('{%s}PaymentMeansID' % CBC), 'Cuota001')

        # Marcar dos veces no duplica la leyenda.
        ubl_sunat.marcar_detraccion(root)
        self.assertEqual(len(root.findall('{%s}Note' % CBC)), 2)

    def test_guia_lleva_order_line_reference(self):
        """Sin cac:OrderLineReference el OSE rechaza la guía con 0306 (esquema UBL 2.1)."""
        guia = ubl_sunat.leer((
            '<DespatchAdvice xmlns="urn:oasis:names:specification:ubl:schema:xsd:DespatchAdvice-2" '
            'xmlns:cac="%s" xmlns:cbc="%s"><cac:DespatchLine><cbc:ID>1</cbc:ID>'
            '<cbc:DeliveredQuantity unitCode="NIU">2</cbc:DeliveredQuantity>'
            '<cac:Item><cbc:Description>Gabinete</cbc:Description></cac:Item></cac:DespatchLine>'
            '</DespatchAdvice>' % (CAC, CBC)).encode())
        self.assertEqual(ubl_sunat.completar_lineas_guia(guia), 1)
        linea = guia.find('{%s}DespatchLine' % CAC)
        self.assertEqual(_hijos(linea), ['ID', 'DeliveredQuantity', 'OrderLineReference', 'Item'])
        self.assertEqual(linea.findtext('{%s}OrderLineReference/{%s}LineID' % (CAC, CBC)), '1')
        self.assertEqual(ubl_sunat.completar_lineas_guia(guia), 0)

    def test_ascii_no_cambia_la_forma_canonica(self):
        """La firma se calcula sobre C14N: debe ser idéntica en UTF-8 y en ASCII."""
        root = _raiz()
        salida = ubl_sunat.serializar_ascii(root)
        self.assertTrue(salida.startswith(b"<?xml version='1.0' encoding='ISO-8859-1'"))
        self.assertTrue(all(byte < 128 for byte in salida))
        self.assertIn(b'Hu&#225;nuco, N&#176; 5', salida)

        c14n = etree.tostring(root, method='c14n')
        self.assertEqual(etree.tostring(ubl_sunat.leer(salida), method='c14n'), c14n)
        self.assertEqual(etree.tostring(ubl_sunat.leer(XML_BASE.encode('utf-8')), method='c14n'), c14n)
