# -*- coding: utf-8 -*-
"""Prueba de contrato con el addon de terceros (commit d9318da).

El plugin extiende métodos internos del addon (los que empiezan con "_") y reescribe el XML que
el addon ya firmó. Si el autor cambia el nombre de esos métodos, sus parámetros o la forma de su
XML, el plugin podría dejar de corregir sin que nadie lo note. Estas pruebas fallan en ese caso:
antes de actualizar el submódulo terceros/, correr `bash scripts/probar_plugin.sh`.
"""
import inspect

from odoo.tests import tagged

from odoo.addons.pe_edi_sunat.tools import cdr_parser, qr_helper, sunat_soap_client, xml_signer
from odoo.addons.pe_edi_sunat.tools import ubl_invoice_builder

from ..tools import ubl_sunat
from .test_comprobante import ComunSunat

# Métodos del addon que el plugin extiende con super(): modelo -> (módulo del addon, métodos).
METODOS_EXTENDIDOS = {
    'account.move': ('pe_edi_sunat', ['_l10n_pe_edi_generate_and_sign', '_l10n_pe_edi_send',
                                      '_get_starting_sequence', 'l10n_pe_edi_series_number']),
    'pe.edi.certificate': ('pe_edi_sunat', ['_load_pkcs12', 'get_private_key_and_certificate']),
    'pe.edi.despatch': ('pe_edi_sunat', ['_generate_xml', '_send', '_check_status']),
}
METODOS_CONTABILIDAD_PRO = ['_l10n_pe_accounting_create_ple_line',
                            '_l10n_pe_accounting_create_detraction_if_needed',
                            '_l10n_pe_accounting_apply_perception']
# Campos del addon que el plugin lee o escribe.
CAMPOS = {
    'account.move': ['l10n_pe_edi_xml_file', 'l10n_pe_edi_hash', 'l10n_pe_edi_qr_data', 'l10n_pe_edi_qr_image',
                     'l10n_pe_edi_issue_time', 'l10n_pe_edi_state', 'l10n_pe_edi_is_required',
                     'l10n_pe_detraction_ids'],
    'res.company': ['l10n_pe_edi_sol_password', 'l10n_pe_edi_gre_client_secret', 'l10n_pe_edi_certificate_id',
                    'l10n_pe_detraction_bank_account_id'],
    'res.partner': ['l10n_pe_is_withholding_agent'],
    'pe.edi.certificate': ['pfx_file', 'password'],
    'pe.edi.despatch': ['xml_file', 'qr_image', 'series', 'correlativo'],
}
# Funciones de las herramientas del addon que el plugin llama, con sus parámetros.
FUNCIONES = [
    (xml_signer.sign_ubl_document, ['xml_root', 'private_key', 'certificate', 'signature_id']),
    (xml_signer.get_signature_digest, ['xml_root']),
    (qr_helper.build_qr_data, ['ruc', 'doc_type_code', 'serie', 'correlativo', 'igv', 'total', 'issue_date',
                               'receiver_doc_type', 'receiver_doc_number', 'digest_value']),
    (qr_helper.build_qr_png_base64, ['data']),
    (sunat_soap_client.send_summary, ['endpoint', 'ruc', 'sol_username', 'sol_password', 'file_name',
                                      'zip_bytes', 'timeout']),
    (sunat_soap_client.get_status, ['endpoint', 'ruc', 'sol_username', 'sol_password', 'ticket', 'timeout']),
    (cdr_parser.parse_cdr_zip, ['zip_bytes']),
]


def _clase_que_define(modelo, metodo, modulo):
    """La clase del addon (no la del plugin) que define ``metodo`` en ``modelo``."""
    for clase in type(modelo).mro():
        if clase.__module__.startswith('odoo.addons.%s.' % modulo) and metodo in vars(clase):
            return clase
    return None


@tagged('post_install', '-at_install', 'l10n_pe_edi_unas')
class TestContratoAddon(ComunSunat):

    def test_metodos_que_el_plugin_extiende(self):
        for modelo, (modulo, metodos) in METODOS_EXTENDIDOS.items():
            for metodo in metodos:
                self.assertIsNotNone(_clase_que_define(self.env[modelo], metodo, modulo),
                                     '%s ya no define %s.%s: revisar el plugin' % (modulo, modelo, metodo))
        for metodo in METODOS_CONTABILIDAD_PRO:
            self.assertIsNotNone(_clase_que_define(self.env['account.move'], metodo, 'l10n_pe_accounting_pro'),
                                 'l10n_pe_accounting_pro ya no define account.move.%s' % metodo)

    def test_campos_que_el_plugin_usa(self):
        for modelo, campos in CAMPOS.items():
            for campo in campos:
                self.assertIn(campo, self.env[modelo]._fields, 'Falta el campo %s.%s del addon' % (modelo, campo))

    def test_funciones_y_parametros(self):
        for funcion, parametros in FUNCIONES:
            self.assertEqual(list(inspect.signature(funcion).parameters), parametros,
                             'Cambió la firma de %s.%s' % (funcion.__module__, funcion.__name__))

    def test_forma_del_xml_original_del_addon(self):
        """El XML que arma el addon, sin el plugin, debe seguir teniendo lo que el plugin corrige:
        el lugar de la firma, una sola forma de pago "Contado" y el TaxTypeCode en cada TaxScheme."""
        factura = self._factura([100.0], [self.exonerado])
        root = ubl_invoice_builder.build_xml_for_move(factura)
        self.assertIsNotNone(root.find('.//{%s}ExtensionContent' % ubl_sunat.EXT))
        terminos = root.findall('{%s}PaymentTerms' % ubl_sunat.CAC)
        self.assertEqual([t.findtext('{%s}PaymentMeansID' % ubl_sunat.CBC) for t in terminos], ['Contado'])
        esquemas = list(root.iter('{%s}TaxScheme' % ubl_sunat.CAC))
        self.assertTrue(esquemas)
        for esquema in esquemas:
            self.assertIsNotNone(esquema.find('{%s}TaxTypeCode' % ubl_sunat.CBC))
        # Si un día el autor corrige el Catálogo 05, esta línea falla: la corrección del plugin
        # sobraría y habría que retirarla.
        self.assertEqual(esquemas[0].findtext('{%s}TaxTypeCode' % ubl_sunat.CBC), 'OTH')
