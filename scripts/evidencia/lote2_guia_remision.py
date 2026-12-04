# Solo la guía de remisión, en transacción que se deshace.
import base64
from odoo import Command
env = env(context=dict(env.context, tz='America/Lima'))
try:
    guia = env['pe.edi.despatch'].create({
        'series': 'T098', 'partner_id': env['res.partner'].search([('vat', '=', '20123456786')], limit=1).id, 'motivo_traslado': '01', 'modalidad_traslado': '02',
        'peso_bruto_total': 25.0, 'punto_partida_ubigeo': '100601',
        'punto_partida_direccion': 'Av. Universitaria km. 2, Tingo María',
        'punto_llegada_ubigeo': '100601', 'punto_llegada_direccion': 'Av. José Gálvez N° 123, Tingo María',
        'vehiculo_placa': 'ABC123', 'conductor_numero_doc': '12345678', 'conductor_nombre': 'JUAN',
        'l10n_pe_unas_conductor_apellidos': 'CONDUCTOR DE PRUEBA', 'l10n_pe_unas_conductor_licencia': 'Q12345678',
        'line_ids': [Command.create({'name': 'Gabinete con puertas', 'quantity': 2,
                                     'product_uom_id': env.ref('uom.product_uom_unit').id})],
    })
    guia.action_generate_xml()
    open('/tmp/16-guia-remision_%s.xml' % guia.name, 'wb').write(base64.b64decode(guia.xml_file))
    print('OK', guia.name)
finally:
    env.cr.rollback()
    print('ROLLBACK')
