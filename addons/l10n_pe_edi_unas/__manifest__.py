# -*- coding: utf-8 -*-
{
    'name': "Perú - Ajustes SUNAT del equipo UNAS",
    'summary': "Plugin sobre pe_edi_sunat: XML aceptado por el OSE, Catálogo 05, forma de pago a "
               "crédito con cuotas, detracción en el XML y secretos SUNAT restringidos.",
    'description': """
Extiende los addons de terceros pe_edi_sunat y l10n_pe_accounting_pro sin modificar su código
(herencia de modelos y de vistas de Odoo):

* XML en ASCII con cabecera ISO-8859-1: el OSE-demo de Nubefact deja de rechazarlo con 2335.
* TaxTypeCode según el Catálogo 05 (exonerado VAT; inafecto, exportación y gratuito FRE; ISC EXC).
* Forma de pago Crédito con cuotas (R.S. 193-2020/SUNAT) a partir del plazo de pago de la factura.
* Detracción (SPOT) en el XML: tipo de operación 1001, leyenda 2006, cuenta del Banco de la Nación
  y monto, con los datos que ya calcula l10n_pe_accounting_pro.
* Clave SOL, secreto GRE y certificado digital visibles solo para el Administrador de Facturación
  Electrónica; quien emite los usa sin poder leerlos.
""",
    'version': '18.0.1.0.0',
    'author': "Grupo de Arquitectura de Software - UNAS",
    'category': 'Accounting/Localizations',
    'license': 'LGPL-3',
    'depends': ['pe_edi_sunat', 'l10n_pe_accounting_pro'],
    'data': [
        'security/ir.model.access.csv',
        'data/res_users_data.xml',
        'data/report_paperformat.xml',
        'data/ir_sequence_data.xml',
        'views/account_move_views.xml',
        'views/res_config_settings_views.xml',
        'views/account_journal_views.xml',
        'views/resumen_sunat_views.xml',
        'views/report_invoice.xml',
        'views/guia_remision_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
