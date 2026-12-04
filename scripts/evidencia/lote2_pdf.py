# Los 3 PDF de evidencia SIN teléfono ni correo personal. Todo se deshace con rollback.
import os
from odoo import Command, fields

SALIDA = '/tmp/pdf_limpios'
os.makedirs(SALIDA, exist_ok=True)
env = env(context=dict(env.context, tz='America/Lima'))
try:
    empresa = env.ref('base.main_company')
    empresa.partner_id.write({'phone': False, 'mobile': False, 'email': False})
    empresa.write({'report_footer': '<p>RUC 20600695771</p>'})
    hoy = fields.Date.context_today(env['account.move'])
    base_f = env['account.journal'].search([('company_id', '=', empresa.id), ('type', '=', 'sale'),
                                             ('l10n_pe_edi_series', '=', 'F009')], limit=1)
    diario = base_f.copy({'name': 'Facturas F098', 'code': 'F098', 'l10n_pe_edi_series': 'F098'})

    def impuesto(codigo):
        return env['account.tax'].search([('company_id', '=', empresa.id), ('type_tax_use', '=', 'sale'),
                                          ('l10n_pe_edi_tax_code', '=', codigo),
                                          ('amount_type', '!=', 'group')], limit=1)

    cliente = env['res.partner'].search([('vat', '=', '20123456786')], limit=1)
    plazo_30 = env['account.payment.term'].create({'name': '30d', 'line_ids': [
        Command.create({'value': 'percent', 'value_amount': 100, 'nb_days': 30})]})
    categoria = env['l10n_pe_accounting.detraction.category'].search([('code', '=', '037')])
    servicio = env['product.product'].create({'name': 'Servicio de consultoría', 'type': 'service',
                                              'l10n_pe_detraction_category_id': categoria.id})
    empresa.l10n_pe_detraction_bank_account_id = env['res.partner.bank'].create({
        'acc_number': '00-031-123456', 'partner_id': empresa.partner_id.id, 'allow_out_payment': True})
    usd = env.ref('base.USD')
    usd.active = True
    env['res.currency.rate'].create({'currency_id': usd.id, 'company_id': empresa.id, 'name': hoy,
                                     'rate': 1 / 3.75})

    def linea(nombre, precio, codigo, cantidad=1, descuento=0, producto=False):
        return {'name': nombre, 'quantity': cantidad, 'price_unit': precio, 'discount': descuento,
                'product_id': producto and producto.id, 'tax_ids': [Command.set(impuesto(codigo).ids)]}

    def factura(lineas, plazo=False, moneda=False):
        mov = env['account.move'].create({
            'move_type': 'out_invoice', 'partner_id': cliente.id, 'journal_id': diario.id, 'invoice_date': hoy,
            'invoice_payment_term_id': plazo and plazo.id, 'currency_id': (moneda or empresa.currency_id).id,
            'invoice_line_ids': [Command.create(l) for l in lineas]})
        mov.action_post()
        mov._l10n_pe_edi_generate_and_sign()
        return mov

    casos = {
        '08-factura-base': factura([linea('Gabinete con puertas', 140.0, '1000', 2)]),
        '09-gratuita': factura([linea('Impresora multifuncional', 500.0, '1000'),
                                linea('Paquete de papel (bonificación)', 12.5, '9996', cantidad=2, descuento=100)]),
        '10-detraccion-usd-credito': factura([linea('Servicio de consultoría', 1000.0, '1000', producto=servicio)],
                                             plazo=plazo_30, moneda=usd),
    }
    for nombre, mov in casos.items():
        pdf, _ = env['ir.actions.report']._render_qweb_pdf('account.report_invoice', res_ids=mov.ids)
        with open('%s/%s_%s.pdf' % (SALIDA, nombre, mov.name), 'wb') as archivo:
            archivo.write(pdf)
        print('OK', nombre, mov.name)
finally:
    env.cr.rollback()
    print('ROLLBACK')
