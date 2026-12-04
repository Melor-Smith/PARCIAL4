# Lote 2 de casos para Nubefact + PDF. NO deja nada en la base: rollback al final.
# Uso: docker compose exec -T odoo odoo shell -c /tmp/odoo.conf -d odoo_docker --no-http < scripts/evidencia/lote2_funciones_nuevas.py
import base64
import os
from odoo import Command, fields

SALIDA = '/tmp/casos2'
os.makedirs(SALIDA, exist_ok=True)
env = env(context=dict(env.context, tz='America/Lima'))


def guardar(nombre, contenido):
    with open('%s/%s' % (SALIDA, nombre), 'wb') as archivo:
        archivo.write(contenido)


try:
    empresa = env.ref('base.main_company')
    hoy = fields.Date.context_today(env['account.move'])
    base_f = env['account.journal'].search([('company_id', '=', empresa.id), ('type', '=', 'sale'),
                                             ('l10n_pe_edi_series', '=', 'F009')], limit=1)
    diario_f = base_f.copy({'name': 'Facturas F098', 'code': 'F098', 'l10n_pe_edi_series': 'F098',
                            'l10n_pe_edi_series_nc': 'FC98', 'l10n_pe_edi_series_nd': 'FD98'})
    diario_b = base_f.copy({'name': 'Boletas B098', 'code': 'B098', 'l10n_pe_edi_series': 'B098'})

    def impuesto(codigo):
        return env['account.tax'].search([('company_id', '=', empresa.id), ('type_tax_use', '=', 'sale'),
                                          ('l10n_pe_edi_tax_code', '=', codigo),
                                          ('amount_type', '!=', 'group')], limit=1)

    def tipo(codigo):
        return env['l10n_latam.document.type'].search([('country_id.code', '=', 'PE'), ('code', '=', codigo)], limit=1)

    cliente = env['res.partner'].search([('vat', '=', '20123456786')], limit=1)
    persona = env['res.partner'].create({'name': 'CLIENTE DE PRUEBA', 'vat': '12345678',
                                         'l10n_latam_identification_type_id': env.ref('l10n_pe.it_DNI').id,
                                         'country_id': env.ref('base.pe').id})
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

    def factura(diario, socio, lineas, plazo=False, moneda=False):
        mov = env['account.move'].create({
            'move_type': 'out_invoice', 'partner_id': socio.id, 'journal_id': diario.id, 'invoice_date': hoy,
            'invoice_payment_term_id': plazo and plazo.id, 'currency_id': (moneda or empresa.currency_id).id,
            'invoice_line_ids': [Command.create(linea) for linea in lineas]})
        mov.action_post()
        return mov

    def linea(nombre, precio, codigo, cantidad=1, descuento=0, producto=False):
        return {'name': nombre, 'quantity': cantidad, 'price_unit': precio, 'discount': descuento,
                'product_id': producto and producto.id, 'tax_ids': [Command.set(impuesto(codigo).ids)]}

    casos = {}
    casos['08-factura-base'] = base_fac = factura(diario_f, cliente, [linea('Gabinete con puertas', 140.0, '1000', 2)])
    casos['09-gratuita'] = gratuita = factura(diario_f, cliente, [
        linea('Impresora multifuncional', 500.0, '1000'),
        linea('Paquete de papel (bonificación)', 12.5, '9996', cantidad=2, descuento=100)])
    casos['10-detraccion-usd-credito'] = factura(diario_f, cliente, [
        linea('Servicio de consultoría', 1000.0, '1000', producto=servicio)], plazo=plazo_30, moneda=usd)
    casos['11-boleta'] = boleta = factura(diario_b, persona, [linea('Útiles de escritorio', 50.0, '1000')])

    nc = base_fac._reverse_moves([{'invoice_date': hoy, 'l10n_latam_document_type_id': tipo('07').id,
                                   'l10n_pe_edi_note_reason_code': '01',
                                   'l10n_pe_edi_note_reason_text': 'Anulación de la operación'}])
    nc.action_post()
    casos['12-nota-credito-FC98'] = nc
    asistente = env['account.debit.note'].with_context(active_model='account.move', active_ids=base_fac.ids).create(
        {'reason': 'Intereses por mora', 'date': hoy, 'copy_lines': False})
    nd = env['account.move'].browse(asistente.create_debit()['res_id'])
    nd.write({'invoice_date': hoy, 'l10n_latam_document_type_id': tipo('08').id,
              'l10n_pe_edi_note_reason_code': '01', 'l10n_pe_edi_note_reason_text': 'Intereses por mora',
              'invoice_line_ids': [Command.create(linea('Intereses por mora', 20.0, '1000'))]})
    nd.action_post()
    casos['13-nota-debito-FD98'] = nd

    for nombre, mov in casos.items():
        mov._l10n_pe_edi_generate_and_sign()
        guardar('%s_%s.xml' % (nombre, mov.name), base64.b64decode(mov.l10n_pe_edi_xml_file))
        print('OK', nombre, mov.name, mov.l10n_latam_document_type_id.code, mov.currency_id.name,
              mov.amount_total, mov.l10n_pe_edi_forma_pago, mov.l10n_pe_edi_issue_time)

    for nombre in ('08-factura-base', '09-gratuita', '10-detraccion-usd-credito'):
        pdf, _ = env['ir.actions.report']._render_qweb_pdf('account.report_invoice', res_ids=casos[nombre].ids)
        guardar('%s_%s.pdf' % (nombre, casos[nombre].name), pdf)

    # Baja de la gratuita (factura) y anulación de la boleta por resumen diario.
    for nombre, mov in (('14-comunicacion-baja', gratuita), ('15-resumen-diario', boleta)):
        mov.l10n_pe_edi_state = 'accepted'  # en Nubefact se envía antes el comprobante
        resumen = env['l10n_pe_edi_unas.resumen'].browse(mov.action_l10n_pe_edi_unas_anular()['res_id'])
        resumen.motivo = 'Error en la emisión'
        resumen.action_generar()
        guardar('%s_%s.xml' % (nombre, resumen.name), base64.b64decode(resumen.xml_file))
        print('OK', nombre, resumen.name, 'anula', mov.name, resumen.hash)

    # Guía de remisión (remitente), transporte privado.
    unidad = env.ref('uom.product_uom_unit')
    guia = env['pe.edi.despatch'].create({
        'series': 'T098', 'partner_id': cliente.id, 'motivo_traslado': '01', 'modalidad_traslado': '02',
        'peso_bruto_total': 25.0, 'punto_partida_ubigeo': '100601',
        'punto_partida_direccion': 'Av. Universitaria km. 2, Tingo María',
        'punto_llegada_ubigeo': '100601', 'punto_llegada_direccion': 'Av. José Gálvez N° 123, Tingo María',
        'vehiculo_placa': 'ABC123', 'conductor_numero_doc': '12345678', 'conductor_nombre': 'CONDUCTOR DE PRUEBA',
        'line_ids': [Command.create({'name': 'Gabinete con puertas', 'quantity': 2, 'product_uom_id': unidad.id})],
    })
    guia.action_generate_xml()
    guardar('16-guia-remision_%s.xml' % guia.name, base64.b64decode(guia.xml_file))
    print('OK 16-guia', guia.name)
finally:
    env.cr.rollback()
    print('ROLLBACK: la base queda como estaba')
