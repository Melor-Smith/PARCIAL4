# Lote 3: evidencia definitiva. A diferencia de los lotes 1 y 2, AQUÍ SÍ SE GUARDA EN LA BASE y
# cada comprobante se ENVÍA A SUNAT BETA desde Odoo, con el flujo normal del plugin (el mismo del
# botón "Generar y enviar a SUNAT"). Se ejecuta como el usuario admin, en hora de Lima.
#
#   docker compose exec -T odoo odoo shell -c /tmp/odoo.conf -d odoo_docker --no-http < scripts/evidencia/lote3_sunat_beta.py
#   docker compose cp odoo:/tmp/lote3/. docs/evidencia-plugin/sunat-beta/lote3/
#
# Requiere la configuración de docs/PARCIAL4_SUNAT.md (certificado, usuario SOL MODDATOS, ambiente
# Beta, cliente RUC 20123456786). Crea lo que falte: diarios F010 y B010 con series de notas,
# cliente con DNI, cliente agente de retención, servicio con detracción y cuenta del Banco de la Nación.
import base64
import os
import time

from odoo import Command, fields
from odoo.exceptions import UserError

SALIDA = '/tmp/lote3'
os.makedirs(SALIDA, exist_ok=True)
admin = env.ref('base.user_admin')
env = env(user=admin.id, context=dict(env.context, tz='America/Lima'))
empresa = env.ref('base.main_company')
hoy = fields.Date.context_today(env['account.move'])
resultados = []


def ruc_valido(base10):
    """Completa un RUC de 10 dígitos con su dígito verificador (módulo 11)."""
    pesos = [5, 4, 3, 2, 7, 6, 5, 4, 3, 2]
    resto = 11 - sum(int(d) * p for d, p in zip(base10, pesos)) % 11
    return base10 + str({10: 0, 11: 1}.get(resto, resto))


def impuesto(codigo):
    return env['account.tax'].search([('company_id', '=', empresa.id), ('type_tax_use', '=', 'sale'),
                                      ('l10n_pe_edi_tax_code', '=', codigo), ('amount_type', '!=', 'group')], limit=1)


def tipo_documento(codigo):
    return env['l10n_latam.document.type'].search([('country_id.code', '=', 'PE'), ('code', '=', codigo)], limit=1)


def diario(codigo, serie, serie_nc, serie_nd):
    existente = env['account.journal'].search([('company_id', '=', empresa.id), ('code', '=', codigo)], limit=1)
    if existente:
        return existente
    base = env['account.journal'].search([('company_id', '=', empresa.id), ('type', '=', 'sale'),
                                          ('l10n_pe_edi_series', '=', 'F009')], limit=1)
    return base.copy({'name': 'Comprobantes %s' % serie, 'code': codigo, 'l10n_pe_edi_series': serie,
                      'l10n_pe_edi_series_nc': serie_nc, 'l10n_pe_edi_series_nd': serie_nd})


def socio(nombre, documento, tipo, **extra):
    existente = env['res.partner'].search([('vat', '=', documento), ('name', '=', nombre)], limit=1)
    return existente or env['res.partner'].create(dict({
        'name': nombre, 'vat': documento, 'country_id': env.ref('base.pe').id,
        'l10n_latam_identification_type_id': env.ref(tipo).id}, **extra))


# --- 1. Configuración ----------------------------------------------------------------------------
# Datos de contacto ficticios: salen al pie de cada PDF.
empresa.partner_id.write({'phone': '000000000', 'mobile': False, 'email': 'contacto@abc-ejemplo.pe'})
empresa.write({'report_footer': '<p>contacto@abc-ejemplo.pe · RUC 20600695771</p>'})
facturas = diario('F010', 'F010', 'FC10', 'FD10')
boletas = diario('B010', 'B010', 'BC10', 'BD10')
bodega = env['res.partner'].search([('vat', '=', '20123456786')], limit=1)
persona = socio('CLIENTE DE PRUEBA', '12345678', 'l10n_pe.it_DNI')
agente = socio('AGENTE RETENEDOR DE PRUEBA S.A.C.', ruc_valido('2060112233'), 'l10n_pe.it_RUC',
               l10n_pe_is_withholding_agent=True, street='Av. Raimondi 123, Tingo María')
categoria = env['l10n_pe_accounting.detraction.category'].search([('code', '=', '037')], limit=1)
servicio = (env['product.product'].search([('name', '=', 'Servicio de consultoría')], limit=1)
            or env['product.product'].create({'name': 'Servicio de consultoría', 'type': 'service',
                                              'l10n_pe_detraction_category_id': categoria.id}))
if not empresa.l10n_pe_detraction_bank_account_id:
    empresa.l10n_pe_detraction_bank_account_id = env['res.partner.bank'].create({
        'acc_number': '00-031-123456', 'partner_id': empresa.partner_id.id, 'allow_out_payment': True})
treinta_dias = env.ref('account.account_payment_term_30days')
env.cr.commit()


# --- 2. Emisión y envío a SUNAT Beta ----------------------------------------------------------------
def linea(nombre, precio, codigo, cantidad=1, descuento=0, producto=False):
    return Command.create({'name': nombre, 'quantity': cantidad, 'price_unit': precio, 'discount': descuento,
                           'product_id': producto and producto.id,
                           'tax_ids': [Command.set(impuesto(codigo).ids)]})


def enviar(clave, mov):
    try:
        mov.action_l10n_pe_edi_generate_and_send()
    except UserError as error:
        print('  RECHAZO', clave, error)
    env.cr.commit()
    resultados.append((clave, mov))
    print('%-22s %-15s estado=%s CDR=%s %s' % (clave, mov.name, mov.l10n_pe_edi_state, mov.l10n_pe_edi_cdr_code,
                                              (mov.l10n_pe_edi_cdr_description or mov.l10n_pe_edi_error_message or '')[:70]))
    return mov


def factura(clave, cliente, lineas, diario_=None, plazo=None):
    mov = env['account.move'].create({
        'move_type': 'out_invoice', 'partner_id': cliente.id, 'journal_id': (diario_ or facturas).id,
        'invoice_date': hoy, 'invoice_payment_term_id': (plazo or env.ref('account.account_payment_term_immediate')).id,
        'invoice_line_ids': lineas})
    mov.action_post()
    env.cr.commit()
    return enviar(clave, mov)


gravada = factura('01-gravada-contado', bodega, [linea('Gabinete con puertas', 140.0, '1000', 2)])
factura('02-exonerada', bodega, [linea('Libros (exonerado)', 100.0, '9997')])
inafecta = factura('03-inafecta', bodega, [linea('Servicio inafecto', 100.0, '9998')])
factura('04-credito', bodega, [linea('Escritorio de oficina', 500.0, '1000', 2)], plazo=treinta_dias)
factura('05-detraccion', bodega, [linea('Servicio de consultoría', 1000.0, '1000', producto=servicio)],
        plazo=treinta_dias)
factura('06-retencion', agente, [linea('Equipo de cómputo', 1000.0, '1000')], plazo=treinta_dias)
factura('07-gratuita', bodega, [linea('Impresora multifuncional', 500.0, '1000'),
                                linea('Paquete de papel (bonificación)', 12.5, '9996', cantidad=2, descuento=100)])
boleta = factura('08-boleta', persona, [linea('Útiles de escritorio', 50.0, '1000')], diario_=boletas)

nota_credito = gravada._reverse_moves([{
    'invoice_date': hoy, 'l10n_latam_document_type_id': tipo_documento('07').id,
    'l10n_pe_edi_note_reason_code': '01', 'l10n_pe_edi_note_reason_text': 'Anulación de la operación'}])
nota_credito.action_post()
env.cr.commit()
enviar('09-nota-credito', nota_credito)

asistente = env['account.debit.note'].with_context(active_model='account.move', active_ids=gravada.ids).create(
    {'reason': 'Intereses por mora', 'date': hoy, 'copy_lines': False})
nota_debito = env['account.move'].browse(asistente.create_debit()['res_id'])
nota_debito.write({'invoice_date': hoy, 'l10n_latam_document_type_id': tipo_documento('08').id,
                   'l10n_pe_edi_note_reason_code': '01', 'l10n_pe_edi_note_reason_text': 'Intereses por mora',
                   'invoice_line_ids': [linea('Intereses por mora', 20.0, '1000')]})
nota_debito.action_post()
env.cr.commit()
enviar('10-nota-debito', nota_debito)

# PDF de cada comprobante, ya con su estado SUNAT (antes de anular el 03 y el 08).
for clave, mov in resultados:
    pdf, _ = env['ir.actions.report']._render_qweb_pdf('account.report_invoice', res_ids=mov.ids)
    with open('%s/%s_%s.pdf' % (SALIDA, clave, mov.name), 'wb') as archivo:
        archivo.write(pdf)


# --- 3. Comunicación de Baja y Resumen Diario (asíncronos: ticket y luego CDR) -----------------------
def anular(clave, mov):
    if mov.l10n_pe_edi_state != 'accepted':
        print('  %s: no se anula, el comprobante no fue aceptado' % clave)
        return None
    resumen = env['l10n_pe_edi_unas.resumen'].browse(mov.action_l10n_pe_edi_unas_anular()['res_id'])
    resumen.motivo = 'Error en la emisión'
    try:
        resumen.action_enviar()
        env.cr.commit()
        for _intento in range(12):
            time.sleep(5)
            resumen.action_consultar()
            env.cr.commit()
            if resumen.state != 'sent':
                break
    except UserError as error:
        print('  RECHAZO', clave, error)
        env.cr.commit()
    print('%-22s %-15s estado=%s ticket=%s CDR=%s %s' % (clave, resumen.name, resumen.state, resumen.ticket,
                                                        resumen.cdr_code, (resumen.cdr_description or resumen.error_message or '')[:70]))
    return resumen


bajas = [r for r in (anular('11-comunicacion-baja', inafecta), anular('12-resumen-diario', boleta)) if r]


# --- 4. Archivos ---------------------------------------------------------------------------------
def guardar(nombre, contenido):
    if contenido:
        with open('%s/%s' % (SALIDA, nombre), 'wb') as archivo:
            archivo.write(base64.b64decode(contenido))


for clave, mov in resultados:
    guardar('%s_%s.xml' % (clave, mov.name), mov.l10n_pe_edi_xml_file)
    guardar('%s_%s-CDR.zip' % (clave, mov.name), mov.l10n_pe_edi_cdr_file)
for resumen, clave in zip(bajas, ('11-comunicacion-baja', '12-resumen-diario')):
    guardar('%s_%s.xml' % (clave, resumen.name), resumen.xml_file)
    guardar('%s_%s-CDR.zip' % (clave, resumen.name), resumen.cdr_file)
print('Archivos en', SALIDA)
