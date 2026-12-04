# -*- coding: utf-8 -*-
import base64

from odoo import fields, models

from odoo.addons.pe_edi_sunat.tools import qr_helper, xml_signer

from ..tools import ubl_sunat
from .account_move import ZONA_PERU


class PeEdiDespatch(models.Model):
    _inherit = 'pe.edi.despatch'

    l10n_pe_unas_conductor_apellidos = fields.Char(string="Apellidos del conductor")
    l10n_pe_unas_conductor_licencia = fields.Char(
        string="Licencia de conducir", help="Número de la licencia del conductor (ej.: Q12345678). "
                                            "La guía en transporte privado la exige.")

    def _generate_xml(self):
        """El addon arma la guía con la estructura antigua: no cumple el esquema UBL 2.1 (falta
        cac:OrderLineReference: Nubefact responde 0306), le falta la hora de emisión (3437) y
        otros datos del formato GRE 2.0, y tiene el mismo problema de tildes que la factura. Se
        completa, se vuelve a firmar con el mismo firmador y certificado, y se escribe en ASCII."""
        resultado = super()._generate_xml()
        root = ubl_sunat.leer(base64.b64decode(self.xml_file))
        ubl_sunat.quitar_firma(root)
        ubl_sunat.completar_lineas_guia(root)
        hora = fields.Datetime.context_timestamp(
            self.with_context(tz=self.env.user.tz or ZONA_PERU), fields.Datetime.now()).strftime('%H:%M:%S')
        ubl_sunat.ajustar_guia_gre_2_0(root, hora, self.l10n_pe_unas_conductor_apellidos,
                                       self.l10n_pe_unas_conductor_licencia)
        llave, x509 = self.company_id.l10n_pe_edi_certificate_id.get_private_key_and_certificate()
        xml_signer.sign_ubl_document(root, llave, x509)
        # Mismo QR que arma el addon, con el hash nuevo.
        socio = self.partner_id
        datos_qr = qr_helper.build_qr_data(
            self.company_id.l10n_pe_edi_get_ruc(), '09', self.series, str(self.correlativo).zfill(8), 0.0, 0.0,
            self.issue_date, socio.l10n_latam_identification_type_id.l10n_pe_vat_code,
            (socio.vat or '').replace('PE', ''), xml_signer.get_signature_digest(root))
        self.write({
            'xml_file': base64.b64encode(ubl_sunat.serializar_ascii(root)),
            'qr_image': qr_helper.build_qr_png_base64(datos_qr),
        })
        return resultado
