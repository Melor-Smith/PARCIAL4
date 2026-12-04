# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.exceptions import ValidationError


class AccountJournal(models.Model):
    _inherit = 'account.journal'

    l10n_pe_edi_series_nc = fields.Char(
        string="Serie para notas de crédito", size=4,
        help="Ej.: FC01 en un diario de facturas, BC01 en uno de boletas. Debe empezar con la misma "
             "letra que la serie del diario (SUNAT: F para notas de facturas, B para notas de boletas).")
    l10n_pe_edi_series_nd = fields.Char(
        string="Serie para notas de débito", size=4, help="Ej.: FD01 o BD01.")

    @api.constrains('l10n_pe_edi_series', 'l10n_pe_edi_series_nc', 'l10n_pe_edi_series_nd')
    def _check_l10n_pe_edi_series_notas(self):
        for diario in self:
            principal = diario.l10n_pe_edi_series
            notas = [s for s in (diario.l10n_pe_edi_series_nc, diario.l10n_pe_edi_series_nd) if s]
            for serie in notas:
                if len(serie) != 4 or not serie.isalnum():
                    raise ValidationError(self.env._(
                        "La serie '%s' debe tener exactamente 4 caracteres alfanuméricos.") % serie)
                if not principal or serie[0] != principal[0]:
                    raise ValidationError(self.env._(
                        "La serie '%(nota)s' debe empezar con la misma letra que la serie del diario "
                        "(%(principal)s).", nota=serie, principal=principal or '-'))
            if len(set(notas + [principal])) != len(notas) + 1:
                raise ValidationError(self.env._(
                    "Las series de facturas, notas de crédito y notas de débito deben ser distintas."))
