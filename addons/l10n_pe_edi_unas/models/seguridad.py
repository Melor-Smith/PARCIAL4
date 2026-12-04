# -*- coding: utf-8 -*-
"""Restricción de secretos que el addon dejó abiertos.

El addon dice en sus comentarios que solo el "Administrador de Facturación Electrónica" puede
ver la clave SOL, el secreto GRE y la contraseña del certificado, pero los campos no tienen
``groups=``: cualquier usuario interno puede leerlos por la API (JSON-RPC). Con el .pfx y su
contraseña se puede firmar comprobantes a nombre de la empresa.

Aquí se redefinen esos campos con ``groups=`` (Odoo fusiona los atributos con los del addon) y
los métodos que los usan para firmar o enviar los leen con ``sudo()``, después de comprobar
que el usuario tiene permiso para emitir.
"""
from odoo import fields, models
from odoo.exceptions import AccessError

GRUPO_ADMIN_SUNAT = 'pe_edi_sunat.group_pe_edi_manager'
GRUPO_USUARIO_SUNAT = 'pe_edi_sunat.group_pe_edi_user'


def _exigir_usuario_sunat(env):
    if not env.su and not env.user.has_group(GRUPO_USUARIO_SUNAT):
        raise AccessError(env._("Solo un usuario de Facturación Electrónica puede usar el certificado "
                                "o las credenciales SUNAT."))


class ResCompany(models.Model):
    _inherit = 'res.company'

    l10n_pe_edi_sol_password = fields.Char(groups=GRUPO_ADMIN_SUNAT)
    l10n_pe_edi_gre_client_secret = fields.Char(groups=GRUPO_ADMIN_SUNAT)


class PeEdiCertificate(models.Model):
    _inherit = 'pe.edi.certificate'

    pfx_file = fields.Binary(groups=GRUPO_ADMIN_SUNAT)
    password = fields.Char(groups=GRUPO_ADMIN_SUNAT)

    def _load_pkcs12(self):
        _exigir_usuario_sunat(self.env)
        return super(PeEdiCertificate, self.sudo())._load_pkcs12()


class PeEdiDespatch(models.Model):
    _inherit = 'pe.edi.despatch'

    def _send(self):
        _exigir_usuario_sunat(self.env)
        return super(PeEdiDespatch, self.sudo())._send()

    def _check_status(self):
        _exigir_usuario_sunat(self.env)
        return super(PeEdiDespatch, self.sudo())._check_status()
