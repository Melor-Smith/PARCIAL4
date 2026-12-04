# Genera XML de prueba de 6 casos SIN dejar nada en la base: todo se deshace con rollback.
# Uso: docker compose exec -T odoo odoo shell -c /tmp/odoo.conf -d odoo_docker --no-http < scripts/evidencia/lote1_prevalidacion.py
import base64
from odoo import Command, fields

SALIDA = '/tmp/casos'
import os
os.makedirs(SALIDA, exist_ok=True)

try:
    empresa = env.ref('base.main_company')
    hoy = fields.Date.context_today(env['account.move'])
    diario_f = env['account.journal'].search([('company_id', '=', empresa.id), ('type', '=', 'sale'),
                                               ('l10n_pe_edi_series', '=', 'F009')], limit=1)
    diario_f = diario_f.copy({'name': 'Facturas descarte', 'code': 'FDES', 'l10n_pe_edi_series': 'F099'})
    diario_b = diario_f.copy({'name': 'Boletas descarte', 'code': 'BDES', 'l10n_pe_edi_series': 'B099'})

    def impuesto(codigo):
        return env['account.tax'].search([('company_id', '=', empresa.id), ('type_tax_use', '=', 'sale'),
                                          ('l10n_pe_edi_tax_code', '=', codigo),
                                          ('amount_type', '!=', 'group')], limit=1)

    cliente_ruc = env['res.partner'].search([('vat', '=', '20123456786')], limit=1)
    cliente_dni = env['res.partner'].create({
        'name': 'CLIENTE DE PRUEBA', 'l10n_latam_identification_type_id': env.ref('l10n_pe.it_DNI').id,
        'vat': '12345678', 'country_id': env.ref('base.pe').id})
    plazo_50 = env['account.payment.term'].create({'name': '50/50', 'line_ids': [
        Command.create({'value': 'percent', 'value_amount': 50, 'nb_days': 30}),
        Command.create({'value': 'percent', 'value_amount': 50, 'nb_days': 60})]})
    plazo_30 = env['account.payment.term'].create({'name': '30d', 'line_ids': [
        Command.create({'value': 'percent', 'value_amount': 100, 'nb_days': 30})]})
    categoria = env['l10n_pe_accounting.detraction.category'].search([('code', '=', '037')])
    servicio = env['product.product'].create({'name': 'Servicio de consultoría', 'type': 'service',
                                              'l10n_pe_detraction_category_id': categoria.id})
    banco = env['res.partner.bank'].create({'acc_number': '00-031-123456', 'partner_id': empresa.partner_id.id,
                                            'allow_out_payment': True})
    empresa.l10n_pe_detraction_bank_account_id = banco

    def factura(diario, cliente, precio, codigo_igv, plazo=False, producto=False, nombre='Gabinete con puertas'):
        mov = env['account.move'].create({
            'move_type': 'out_invoice', 'partner_id': cliente.id, 'journal_id': diario.id,
            'invoice_date': hoy, 'invoice_payment_term_id': plazo and plazo.id,
            'invoice_line_ids': [Command.create({'name': nombre, 'product_id': producto and producto.id,
                                                 'quantity': 1, 'price_unit': precio,
                                                 'tax_ids': [Command.set(impuesto(codigo_igv).ids)]})]})
        mov.action_post()
        return mov

    casos = {
        '1-gravada-contado': factura(diario_f, cliente_ruc, 280.0, '1000'),
        '2-exonerada': factura(diario_f, cliente_ruc, 100.0, '9997', nombre='Libros (exonerado)'),
        '3-inafecta': factura(diario_f, cliente_ruc, 100.0, '9998', nombre='Servicio inafecto'),
        '4-credito-2-cuotas': factura(diario_f, cliente_ruc, 1000.0, '1000', plazo=plazo_50),
        '5-detraccion-credito': factura(diario_f, cliente_ruc, 1000.0, '1000', plazo=plazo_30,
                                        producto=servicio, nombre='Servicio de consultoría'),
        '6-boleta-dni': factura(diario_b, cliente_dni, 50.0, '1000', nombre='Útiles de escritorio'),
    }
    original = casos['1-gravada-contado']
    reversa = original._reverse_moves([{'ref': 'Anulación de la operación',
                                        'l10n_pe_edi_note_reason_code': '01',
                                        'l10n_pe_edi_note_reason_text': 'Anulación de la operación',
                                        'invoice_date': hoy, 'l10n_latam_document_type_id': env['l10n_latam.document.type'].search([('country_id.code', '=', 'PE'), ('code', '=', '07')], limit=1).id}])
    reversa.action_post()
    casos['7-nota-credito'] = reversa

    for nombre, mov in casos.items():
        mov._l10n_pe_edi_generate_and_sign()
        ruta = '%s/%s_%s.xml' % (SALIDA, nombre, mov.l10n_latam_document_number)
        with open(ruta, 'wb') as archivo:
            archivo.write(base64.b64decode(mov.l10n_pe_edi_xml_file))
        print('OK', nombre, mov.l10n_latam_document_number, mov.l10n_latam_document_type_id.code,
              mov.amount_total, mov.l10n_pe_edi_forma_pago, mov.l10n_pe_edi_hash)

    # Caso 2b: la misma exonerada con el TaxTypeCode OTH del addon original (sin la correccion
    # del Catalogo 05), para comparar en Nubefact. Se firma con el mismo certificado.
    from odoo.addons.pe_edi_sunat.tools import xml_signer
    from odoo.addons.l10n_pe_edi_unas.tools import ubl_sunat
    exo = factura(diario_f, cliente_ruc, 100.0, '9997', nombre='Libros (exonerado)')
    exo._l10n_pe_edi_generate_and_sign()
    raiz = ubl_sunat.leer(base64.b64decode(exo.l10n_pe_edi_xml_file))
    ubl_sunat.quitar_firma(raiz)
    for esquema in raiz.iter('{%s}TaxScheme' % ubl_sunat.CAC):
        esquema.find('{%s}TaxTypeCode' % ubl_sunat.CBC).text = 'OTH'
    llave, cert = empresa.l10n_pe_edi_certificate_id.get_private_key_and_certificate()
    xml_signer.sign_ubl_document(raiz, llave, cert)
    with open('%s/2b-exonerada-SIN-plugin-OTH_%s.xml' % (SALIDA, exo.l10n_latam_document_number), 'wb') as f:
        f.write(ubl_sunat.serializar_ascii(raiz))
    print('OK 2b', exo.l10n_latam_document_number)
finally:
    env.cr.rollback()
    print('ROLLBACK: la base queda como estaba')
