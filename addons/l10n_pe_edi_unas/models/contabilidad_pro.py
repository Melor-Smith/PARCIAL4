# -*- coding: utf-8 -*-
"""Compatibilidad de l10n_pe_accounting_pro con usuarios que solo facturan.

Al validar CUALQUIER factura, l10n_pe_accounting_pro crea la línea del Registro de Ventas (PLE)
y, si corresponde, la detracción o la percepción, con los permisos del usuario. Esos modelos
solo los puede escribir su grupo "Contador": un facturador que no es contador recibe AccessError
al validar. Además su pestaña "Perú - Contabilidad Pro" de la factura lee esos modelos, así que
el facturador ni siquiera puede abrir la factura (prueba test_facturador_sin_rol_de_contador).

Son registros automáticos derivados de la factura (como los apuntes contables), no datos que
el usuario escriba: se crean con sudo(). Y la pestaña se muestra solo al Contador (vista
views/account_move_views.xml de este módulo).
"""
from odoo import models


class AccountMove(models.Model):
    _inherit = 'account.move'

    def _l10n_pe_accounting_create_ple_line(self):
        return super(AccountMove, self.sudo())._l10n_pe_accounting_create_ple_line()

    def _l10n_pe_accounting_create_detraction_if_needed(self):
        return super(AccountMove, self.sudo())._l10n_pe_accounting_create_detraction_if_needed()

    def _l10n_pe_accounting_apply_perception(self):
        return super(AccountMove, self.sudo())._l10n_pe_accounting_apply_perception()
