# -*- coding: utf-8 -*-
"""Pruebas de integración: facturas reales en una empresa peruana de prueba, firmadas con un
certificado autofirmado generado en la prueba. No se envía nada a SUNAT ni a Nubefact."""
import base64
import hashlib
from datetime import datetime, timedelta, timezone

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID
from lxml import etree

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon

from ..tools import ubl_sunat

DS = 'http://www.w3.org/2000/09/xmldsig#'
CAC = ubl_sunat.CAC
CBC = ubl_sunat.CBC


def _pfx_de_prueba(clave):
    llave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    nombre = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'PRUEBA UNAS')])
    ahora = datetime.now(timezone.utc)
    certificado = (x509.CertificateBuilder().subject_name(nombre).issuer_name(nombre)
                   .public_key(llave.public_key()).serial_number(x509.random_serial_number())
                   .not_valid_before(ahora - timedelta(days=1)).not_valid_after(ahora + timedelta(days=365))
                   .sign(llave, hashes.SHA256()))
    return pkcs12.serialize_key_and_certificates(
        b'prueba', llave, certificado, None, serialization.BestAvailableEncryption(clave))


def verificar_firma(xml_bytes):
    """Verificación XMLDSig independiente del firmador: SignatureValue con la llave pública del
    certificado incluido, y DigestValue recalculado sin la firma (transformada enveloped).
    Devuelve el DigestValue."""
    root = etree.fromstring(xml_bytes)
    firma = root.find('.//{%s}Signature' % DS)
    signed_info = etree.tostring(firma.find('{%s}SignedInfo' % DS), method='c14n')
    certificado = x509.load_der_x509_certificate(
        base64.b64decode(firma.findtext('.//{%s}X509Certificate' % DS)))
    certificado.public_key().verify(base64.b64decode(firma.findtext('{%s}SignatureValue' % DS)),
                                    signed_info, padding.PKCS1v15(), hashes.SHA256())
    digest = firma.findtext('.//{%s}DigestValue' % DS)
    firma.getparent().remove(firma)
    calculado = base64.b64encode(hashlib.sha256(etree.tostring(root, method='c14n')).digest()).decode()
    if calculado != digest:
        raise AssertionError('DigestValue no coincide: %s != %s' % (calculado, digest))
    return digest


class ComunSunat(AccountTestInvoicingCommon):
    """Empresa peruana de prueba con certificado, diario F001, cliente, impuestos y plazos. Sin
    pruebas propias: la heredan TestComprobanteSunat y TestContratoAddon."""

    @classmethod
    @AccountTestInvoicingCommon.setup_country('pe')
    def setUpClass(cls):
        super().setUpClass()
        # Las pruebas corren con un usuario contador (no superusuario): como en una empresa real,
        # quien configura el certificado es el Administrador de Facturación Electrónica.
        cls.env.user.groups_id += (cls.env.ref('pe_edi_sunat.group_pe_edi_manager')
                                   + cls.env.ref('l10n_pe_accounting_pro.group_l10n_pe_accounting_user'))
        # Un usuario en Perú: sin zona, entre las 19:00 y la medianoche de Lima la fecha UTC ya es
        # la de mañana y las fechas de factura, vencimiento y generación no coincidirían.
        cls.env.user.tz = 'America/Lima'
        cls.empresa = cls.company_data['company']
        cls.empresa.partner_id.write({
            'l10n_latam_identification_type_id': cls.env.ref('l10n_pe.it_RUC').id,
            'vat': '20600695771',
            'street': 'Av. Universitaria km 1.5',
        })
        certificado = cls.env['pe.edi.certificate'].create({
            'name': 'Prueba', 'company_id': cls.empresa.id,
            'pfx_file': base64.b64encode(_pfx_de_prueba(b'clave-prueba')),
            'password': 'clave-prueba',
        })
        cls.empresa.l10n_pe_edi_certificate_id = certificado
        cls.diario = cls.company_data['default_journal_sale']
        cls.diario.write({'l10n_latam_use_documents': True, 'l10n_pe_edi_series': 'F001'})

        cls.cliente = cls.env['res.partner'].create({
            'name': 'BODEGA DE PRUEBA S.A.C.',
            'l10n_latam_identification_type_id': cls.env.ref('l10n_pe.it_RUC').id,
            'vat': '20123456786',
            'country_id': cls.env.ref('base.pe').id,
        })

        def impuesto(codigo):
            return cls.env['account.tax'].search([
                ('company_id', '=', cls.empresa.id), ('type_tax_use', '=', 'sale'),
                ('l10n_pe_edi_tax_code', '=', codigo), ('amount_type', '!=', 'group')], limit=1)
        cls.igv, cls.exonerado, cls.inafecto = impuesto('1000'), impuesto('9997'), impuesto('9998')
        cls.gratuito = impuesto('9996')

        cls.plazo_50_50 = cls.env['account.payment.term'].create({
            'name': '50% a 30 días, 50% a 60 días',
            'line_ids': [Command.create({'value': 'percent', 'value_amount': 50, 'nb_days': 30}),
                         Command.create({'value': 'percent', 'value_amount': 50, 'nb_days': 60})],
        })
        cls.plazo_30 = cls.env['account.payment.term'].create({
            'name': '30 días',
            'line_ids': [Command.create({'value': 'percent', 'value_amount': 100, 'nb_days': 30})],
        })

    def _hoy(self):
        """Fecha de hoy como la ve el formulario. Con una fecha fija anterior, Odoo deja el
        vencimiento en hoy y la factura pasa a ser (con razón) una venta a crédito."""
        return fields.Date.context_today(self.env['account.move'])

    def _factura(self, montos, impuestos, plazo=None, productos=None):
        factura = self.init_invoice('out_invoice', partner=self.cliente,
                                    invoice_date=self._hoy(),
                                    amounts=montos, products=productos, taxes=impuestos)
        if plazo:
            factura.invoice_payment_term_id = plazo
        factura.action_post()
        return factura

    def _emitir(self, factura):
        factura._l10n_pe_edi_generate_and_sign()
        return base64.b64decode(factura.l10n_pe_edi_xml_file)


@tagged('post_install', '-at_install', 'l10n_pe_edi_unas')
class TestComprobanteSunat(ComunSunat):

    def test_hora_de_lima_si_el_usuario_no_tiene_zona(self):
        self.env.user.tz = False
        factura = self._factura([10.0], [self.igv])
        self._emitir(factura)
        lima = fields.Datetime.context_timestamp(factura.with_context(tz='America/Lima'), fields.Datetime.now())
        emitida = datetime.strptime(factura.l10n_pe_edi_issue_time, '%H:%M:%S')
        diferencia = abs((lima.hour * 60 + lima.minute) - (emitida.hour * 60 + emitida.minute))
        self.assertLessEqual(min(diferencia, 1440 - diferencia), 2, 'La hora de emisión debe ser la de Lima')

    def test_operacion_gratuita(self):
        """Bonificación: línea con descuento 100 % e impuesto gratuito (9996), junto a una gravada."""
        factura = self.env['account.move'].create({
            'move_type': 'out_invoice', 'partner_id': self.cliente.id, 'invoice_date': self._hoy(),
            'invoice_line_ids': [
                Command.create({'name': 'Producto vendido', 'quantity': 1, 'price_unit': 100.0,
                                'tax_ids': [Command.set(self.igv.ids)]}),
                Command.create({'name': 'Producto de regalo', 'quantity': 2, 'price_unit': 25.0,
                                'discount': 100.0, 'tax_ids': [Command.set(self.gratuito.ids)]}),
            ],
        })
        factura.action_post()
        self.assertEqual(factura.amount_total, 118.0)
        xml = self._emitir(factura)
        verificar_firma(xml)
        root = etree.fromstring(xml)
        regalo = root.findall('{%s}InvoiceLine' % CAC)[1]
        self.assertEqual(regalo.findtext('{%s}LineExtensionAmount' % CBC), '50.00')
        self.assertEqual(regalo.findtext('.//{%s}PriceTypeCode' % CBC), '02')
        self.assertEqual(regalo.findtext('.//{%s}AlternativeConditionPrice/{%s}PriceAmount' % (CAC, CBC)), '25.00')
        self.assertEqual(regalo.findtext('{%s}Price/{%s}PriceAmount' % (CAC, CBC)), '0.00')
        self.assertEqual(regalo.findtext('.//{%s}TaxExemptionReasonCode' % CBC), '21')
        bases = {s.findtext('.//{%s}TaxScheme/{%s}ID' % (CAC, CBC)): s.findtext('{%s}TaxableAmount' % CBC)
                 for s in root.findall('{%s}TaxTotal/{%s}TaxSubtotal' % (CAC, CAC))}
        self.assertEqual(bases, {'1000': '100.00', '9996': '50.00'})
        self.assertIn('1002', [n.get('languageLocaleID') for n in root.findall('{%s}Note' % CBC)])
        self.assertEqual(root.findtext('{%s}LegalMonetaryTotal/{%s}PayableAmount' % (CAC, CBC)), '118.00')

    def _tipo(self, codigo):
        return self.env['l10n_latam.document.type'].search(
            [('country_id.code', '=', 'PE'), ('code', '=', codigo)], limit=1)

    def test_series_propias_para_notas(self):
        """Sin series para notas, el addon numeraría la primera nota de débito igual que la primera
        factura. Con ellas, cada serie lleva su correlativo."""
        self.diario.write({'l10n_pe_edi_series_nc': 'FC01', 'l10n_pe_edi_series_nd': 'FD01'})
        factura = self._factura([200.0], [self.igv])
        self.assertTrue(factura.name.startswith('F001-'))

        nota_credito = factura._reverse_moves([{
            'invoice_date': self._hoy(), 'l10n_latam_document_type_id': self._tipo('07').id,
            'l10n_pe_edi_note_reason_code': '01', 'l10n_pe_edi_note_reason_text': 'Anulación de la operación'}])
        nota_credito.action_post()
        self.assertEqual(nota_credito.name, 'FC01-00000001')

        asistente = self.env['account.debit.note'].with_context(
            active_model='account.move', active_ids=factura.ids).create({
                'reason': 'Intereses por mora', 'date': self._hoy(), 'copy_lines': True})
        nota_debito = self.env['account.move'].browse(asistente.create_debit()['res_id'])
        nota_debito.write({'invoice_date': self._hoy(), 'l10n_pe_edi_note_reason_code': '01',
                           'l10n_pe_edi_note_reason_text': 'Intereses por mora',
                           'l10n_latam_document_type_id': self._tipo('08').id})
        nota_debito.action_post()
        self.assertEqual(nota_debito.name, 'FD01-00000001')

        otra = self._factura([10.0], [self.igv])
        self.assertEqual(int(otra.name.split('-')[1]), int(factura.name.split('-')[1]) + 1)

        for nota, raiz in ((nota_credito, 'CreditNote'), (nota_debito, 'DebitNote')):
            xml = self._emitir(nota)
            verificar_firma(xml)
            root = etree.fromstring(xml)
            self.assertEqual(etree.QName(root).localname, raiz)
            self.assertEqual(root.findtext('.//{%s}BillingReference//{%s}ID' % (CAC, CBC)), factura.name)

        with self.assertRaisesRegex(Exception, 'misma letra'):
            self.diario.l10n_pe_edi_series_nc = 'BC01'

    def test_comunicacion_de_baja_y_resumen_diario(self):
        factura = self._factura([100.0], [self.igv])
        self._emitir(factura)
        factura.l10n_pe_edi_state = 'accepted'  # sin enviar a SUNAT: se simula su respuesta
        accion = factura.action_l10n_pe_edi_unas_anular()
        baja = self.env['l10n_pe_edi_unas.resumen'].browse(accion['res_id'])
        self.assertEqual(baja.tipo, 'RA')
        baja.action_generar()
        hoy = self._hoy().strftime('%Y%m%d')
        self.assertEqual(baja.name, 'RA-%s-1' % hoy)
        self.assertEqual(baja.xml_filename, '20600695771-RA-%s-1.xml' % hoy)
        xml = base64.b64decode(baja.xml_file)
        self.assertTrue(all(byte < 128 for byte in xml))
        self.assertEqual(verificar_firma(xml), baja.hash)
        root = etree.fromstring(xml)
        self.assertEqual(etree.QName(root).localname, 'VoidedDocuments')
        sac = '{urn:sunat:names:specification:ubl:peru:schema:xsd:SunatAggregateComponents-1}'
        self.assertEqual(root.findtext('.//%sDocumentSerialID' % sac), 'F001')
        self.assertEqual(root.findtext('.//%sDocumentNumberID' % sac), str(int(factura.name.split('-')[1])))

        # Boleta a un cliente con DNI: se anula con el Resumen Diario (estado 3).
        diario_b = self.diario.copy({'name': 'Boletas', 'code': 'BOL', 'l10n_pe_edi_series': 'B001'})
        persona = self.env['res.partner'].create({
            'name': 'CLIENTE DE PRUEBA', 'vat': '12345678',
            'l10n_latam_identification_type_id': self.env.ref('l10n_pe.it_DNI').id})
        boleta = self.init_invoice('out_invoice', partner=persona, invoice_date=self._hoy(),
                                   amounts=[50.0], taxes=[self.igv], journal=diario_b, post=True)
        self.assertEqual(boleta.l10n_latam_document_type_id.code, '03')
        self._emitir(boleta)
        boleta.l10n_pe_edi_state = 'accepted'
        resumen = self.env['l10n_pe_edi_unas.resumen'].browse(boleta.action_l10n_pe_edi_unas_anular()['res_id'])
        self.assertEqual(resumen.tipo, 'RC')
        resumen.action_generar()
        root = etree.fromstring(base64.b64decode(resumen.xml_file))
        self.assertEqual(etree.QName(root).localname, 'SummaryDocuments')
        linea = root.find('%sSummaryDocumentsLine' % sac)
        self.assertEqual(linea.findtext('{%s}ID' % CBC), boleta.name)
        self.assertEqual(linea.findtext('.//{%s}ConditionCode' % CBC), '3')
        self.assertEqual(linea.findtext('%sTotalAmount' % sac), '59.00')
        self.assertEqual(linea.findtext('.//{%s}CustomerAssignedAccountID' % CBC), '12345678')
        self.assertEqual(linea.findtext('{%s}TaxTotal/{%s}TaxAmount' % (CAC, CBC)), '9.00')
        # SUNAT Beta exige la base y la tasa del IGV en cada línea (error 2992 sin ellas).
        subtotal = linea.find('{%s}TaxTotal/{%s}TaxSubtotal' % (CAC, CAC))
        self.assertEqual(subtotal.findtext('{%s}TaxableAmount' % CBC), '50.00')
        self.assertEqual(subtotal.findtext('{%s}TaxCategory/{%s}Percent' % (CAC, CBC)), '18.00')

        # Una boleta no puede ir en una Comunicación de Baja.
        with self.assertRaisesRegex(Exception, 'Comunicación de Baja es para facturas'):
            baja.copy({'move_ids': [Command.set(boleta.ids)]})

    def test_retencion_del_igv(self):
        """Cliente agente de retención y operación mayor a S/ 700: AllowanceCharge 62 (3 %) y el
        crédito por el monto neto (total - retención). Por debajo de S/ 700 no hay retención."""
        agente = self.cliente.copy({'name': 'AGENTE DE RETENCION S.A.', 'l10n_pe_is_withholding_agent': True})
        factura = self.init_invoice('out_invoice', partner=agente, invoice_date=self._hoy(),
                                    amounts=[1000.0], taxes=[self.igv])
        factura.invoice_payment_term_id = self.plazo_30
        factura.action_post()
        xml = self._emitir(factura)
        verificar_firma(xml)
        root = etree.fromstring(xml)
        cargo = root.find('{%s}AllowanceCharge' % CAC)
        self.assertEqual(cargo.findtext('{%s}ChargeIndicator' % CBC), 'false')
        self.assertEqual(cargo.findtext('{%s}AllowanceChargeReasonCode' % CBC), '62')
        self.assertEqual(cargo.findtext('{%s}MultiplierFactorNumeric' % CBC), '0.03')
        self.assertEqual(cargo.findtext('{%s}Amount' % CBC), '35.40')
        self.assertEqual(cargo.findtext('{%s}BaseAmount' % CBC), '1180.00')
        # Orden del esquema UBL: después de la forma de pago y antes de los impuestos.
        self.assertEqual(etree.QName(cargo.getnext()).localname, 'TaxTotal')
        credito, cuota = root.findall('{%s}PaymentTerms' % CAC)
        self.assertEqual(credito.findtext('{%s}Amount' % CBC), '1144.60')
        self.assertEqual(cuota.findtext('{%s}Amount' % CBC), '1144.60')

        pequena = self.init_invoice('out_invoice', partner=agente, invoice_date=self._hoy(),
                                    amounts=[500.0], taxes=[self.igv], post=True)
        self.assertIsNone(etree.fromstring(self._emitir(pequena)).find('{%s}AllowanceCharge' % CAC))

    def test_bajas_sin_numeros_repetidos_y_con_plazo(self):
        """Dos bajas del mismo día reciben números distintos (secuencia de Odoo), y una baja
        fuera del plazo de 7 días se rechaza antes de enviarla a SUNAT."""
        nombres = []
        for _vez in range(2):
            factura = self._factura([10.0], [self.igv])
            self._emitir(factura)
            factura.l10n_pe_edi_state = 'accepted'
            baja = self.env['l10n_pe_edi_unas.resumen'].browse(factura.action_l10n_pe_edi_unas_anular()['res_id'])
            baja.action_generar()
            nombres.append(baja.name)
        dia = self._hoy().strftime('%Y%m%d')
        self.assertEqual(nombres, ['RA-%s-1' % dia, 'RA-%s-2' % dia])

        antigua = self.init_invoice('out_invoice', partner=self.cliente, amounts=[10.0], taxes=[self.igv],
                                    invoice_date=self._hoy() - timedelta(days=8), post=True)
        self._emitir(antigua)
        antigua.l10n_pe_edi_state = 'accepted'
        baja = self.env['l10n_pe_edi_unas.resumen'].browse(antigua.action_l10n_pe_edi_unas_anular()['res_id'])
        with self.assertRaisesRegex(UserError, 'Fuera de plazo'):
            baja.action_generar()

    def test_xml_ascii_y_firma_valida(self):
        factura = self._factura([280.0], [self.igv])
        self.assertEqual(factura.l10n_latam_document_type_id.code, '01')
        xml = self._emitir(factura)

        self.assertTrue(xml.startswith(b"<?xml version='1.0' encoding='ISO-8859-1'"))
        self.assertTrue(all(byte < 128 for byte in xml), 'El XML debe ser solo ASCII')
        digest = verificar_firma(xml)
        self.assertEqual(factura.l10n_pe_edi_hash, digest)
        self.assertTrue(factura.l10n_pe_edi_qr_data.endswith('|' + digest))
        self.assertEqual(factura.l10n_pe_edi_state, 'to_send')
        self.assertEqual(factura.l10n_pe_edi_forma_pago, 'contado')

        root = etree.fromstring(xml)
        self.assertEqual(root.findtext('{%s}ID' % CBC), factura.l10n_latam_document_number)
        self.assertEqual(root.find('{%s}LegalMonetaryTotal/{%s}PayableAmount' % (CAC, CBC)).text, '330.40')
        self.assertEqual([t.findtext('{%s}PaymentMeansID' % CBC) for t in root.findall('{%s}PaymentTerms' % CAC)],
                         ['Contado'])

    def test_catalogo_05_exonerado_e_inafecto(self):
        xml = self._emitir(self._factura([100.0], [self.exonerado]))
        tipos = {e.findtext('{%s}ID' % CBC): e.findtext('{%s}TaxTypeCode' % CBC)
                 for e in etree.fromstring(xml).iter('{%s}TaxScheme' % CAC)}
        self.assertEqual(tipos, {'9997': 'VAT'})
        verificar_firma(xml)

        xml = self._emitir(self._factura([100.0], [self.inafecto]))
        tipos = {e.findtext('{%s}ID' % CBC): e.findtext('{%s}TaxTypeCode' % CBC)
                 for e in etree.fromstring(xml).iter('{%s}TaxScheme' % CAC)}
        self.assertEqual(tipos, {'9998': 'FRE'})

    def test_credito_en_cuotas(self):
        factura = self._factura([1000.0], [self.igv], plazo=self.plazo_50_50)
        self.assertEqual(factura.l10n_pe_edi_forma_pago, 'credito')
        root = etree.fromstring(self._emitir(factura))
        terminos = root.findall('{%s}PaymentTerms' % CAC)
        self.assertEqual([t.findtext('{%s}PaymentMeansID' % CBC) for t in terminos],
                         ['Credito', 'Cuota001', 'Cuota002'])
        self.assertEqual([t.findtext('{%s}Amount' % CBC) for t in terminos], ['1180.00', '590.00', '590.00'])
        self.assertEqual([t.findtext('{%s}PaymentDueDate' % CBC) for t in terminos[1:]],
                         [(self._hoy() + timedelta(days=d)).isoformat() for d in (30, 60)])

    def _servicio_con_detraccion(self):
        categoria = self.env['l10n_pe_accounting.detraction.category'].search([('code', '=', '037')])
        return self.env['product.product'].create({
            'name': 'Servicio de consultoría', 'type': 'service', 'lst_price': 1000.0,
            'l10n_pe_detraction_category_id': categoria.id,
        })

    def _cuenta_detracciones(self):
        # Odoo 18 exige que un administrador marque como de confianza las cuentas de la empresa.
        self.empresa.l10n_pe_detraction_bank_account_id = self.env['res.partner.bank'].create({
            'acc_number': '00-031-123456', 'partner_id': self.empresa.partner_id.id,
            'allow_out_payment': True})

    def test_detraccion_a_credito(self):
        servicio = self._servicio_con_detraccion()
        factura = self._factura([], [self.igv], plazo=self.plazo_30, productos=[servicio])
        self.assertEqual(factura.amount_total, 1180.0)
        self.assertEqual(factura.l10n_pe_detraction_ids.detraction_amount, 141.6)

        # Sin la cuenta del Banco de la Nación, SUNAT rechazaría la factura: el plugin avisa antes.
        with self.assertRaisesRegex(UserError, 'Banco de la Naci'):
            factura._l10n_pe_edi_generate_and_sign()

        self._cuenta_detracciones()
        xml = self._emitir(factura)
        verificar_firma(xml)
        root = etree.fromstring(xml)
        self.assertEqual(root.find('{%s}InvoiceTypeCode' % CBC).get('listID'), '1001')
        self.assertIn('2006', [n.get('languageLocaleID') for n in root.findall('{%s}Note' % CBC)])
        spot, credito, cuota = root.findall('{%s}PaymentTerms' % CAC)
        self.assertEqual((spot.findtext('{%s}PaymentMeansID' % CBC), spot.findtext('{%s}PaymentPercent' % CBC),
                          spot.findtext('{%s}Amount' % CBC)), ('037', '12.00', '141.60'))
        # Monto neto pendiente de pago = 1180.00 - 141.60.
        self.assertEqual(credito.findtext('{%s}Amount' % CBC), '1038.40')
        self.assertEqual(cuota.findtext('{%s}Amount' % CBC), '1038.40')

    def test_facturador_sin_rol_de_contador(self):
        """Un facturador (Facturación + Usuario SUNAT, sin el rol "Contador" de
        l10n_pe_accounting_pro) debe poder abrir, validar y emitir una factura con detracción.
        Sin el plugin falla: l10n_pe_accounting_pro crea el PLE y la detracción con los permisos
        del usuario, y su pestaña de la factura lee modelos que solo ve el Contador."""
        servicio = self._servicio_con_detraccion()
        self._cuenta_detracciones()
        facturador = self.env['res.users'].create({
            'name': 'Facturador', 'login': 'facturador_unas',
            'company_id': self.empresa.id, 'company_ids': [Command.set(self.empresa.ids)],
            'groups_id': [Command.set([self.env.ref('account.group_account_invoice').id,
                                       self.env.ref('pe_edi_sunat.group_pe_edi_user').id])],
        })
        # Form reproduce lo que hace el navegador al abrir y llenar la factura.
        with Form(self.env['account.move'].with_user(facturador).with_company(self.empresa)
                  .with_context(default_move_type='out_invoice')) as formulario:
            formulario.partner_id = self.cliente
            formulario.invoice_date = self._hoy()
            with formulario.invoice_line_ids.new() as linea:
                linea.product_id = servicio
                linea.tax_ids.clear()
                linea.tax_ids.add(self.igv)
        factura = formulario.save()
        factura.action_post()
        self.assertEqual(factura.state, 'posted')
        self.assertTrue(factura.sudo().l10n_pe_detraction_ids)
        factura._l10n_pe_edi_generate_and_sign()
        root = etree.fromstring(base64.b64decode(factura.sudo().l10n_pe_edi_xml_file))
        self.assertEqual(root.find('{%s}InvoiceTypeCode' % CBC).get('listID'), '1001')

    def test_secretos_solo_para_administrador_sunat(self):
        self.empresa.l10n_pe_edi_sol_password = 'clave-sol'
        emisor = self.env['res.users'].create({
            'name': 'Emisor', 'login': 'emisor_unas',
            'company_id': self.empresa.id, 'company_ids': [Command.set(self.empresa.ids)],
            'groups_id': [Command.set([self.env.ref('base.group_user').id,
                                       self.env.ref('pe_edi_sunat.group_pe_edi_user').id])],
        })
        empresa = self.empresa.with_user(emisor)
        with self.assertRaises(AccessError):
            empresa.read(['l10n_pe_edi_sol_password'])
        with self.assertRaises(AccessError):
            empresa.l10n_pe_edi_certificate_id.read(['password'])

        # Pero sí puede emitir: el plugin lee el certificado con permisos elevados.
        factura = self._factura([50.0], [self.igv])
        factura.with_user(emisor)._l10n_pe_edi_generate_and_sign()
        verificar_firma(base64.b64decode(factura.l10n_pe_edi_xml_file))

        # Un usuario interno cualquiera no puede usar el certificado.
        vendedor = emisor.copy({'login': 'vendedor_unas',
                                'groups_id': [Command.set([self.env.ref('base.group_user').id])]})
        with self.assertRaises(AccessError):
            empresa.l10n_pe_edi_certificate_id.with_user(vendedor).get_private_key_and_certificate()
