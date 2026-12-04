# Deja la base de Odoo 18 lista para una empresa peruana. Se ejecuta con el shell de Odoo:
#   odoo shell -d <base> --no-http < config/configurar_peru.py
# En Docker lo hace config/iniciar.sh en el primer arranque; en WSL se ejecuta a mano (README).
#
# El orden importa: Odoo 18 elige el plan contable según el PAÍS DE LA EMPRESA en el momento
# de instalar Facturación (account). Si la empresa aún no es peruana se carga el plan genérico,
# y después ya no se puede pasar al PCGE ni cambiar la moneda ("Oh snap!", incidencia 4).
# Por eso primero se fija Perú y PEN, y solo después se instalan los módulos.
#
# Variables de entorno (todas opcionales):
#   EMPRESA_NOMBRE       razón social (por defecto "Mi Empresa SAC")
#   EMPRESA_RUC          RUC de 11 dígitos; Odoo valida el dígito verificador
#   ODOO_ADMIN_PASSWORD  contraseña del usuario admin (si falta, no se cambia)
#   ODOO_REPORT_URL      dirección desde la que wkhtmltopdf baja los estilos de los PDF
import os

import odoo

MODULOS = ['sale_management', 'account', 'l10n_pe']  # Ventas, Facturación, Perú - Contabilidad


def entorno(**contexto):
    """Entorno nuevo: tras instalar módulos el registro de modelos cambia y el anterior queda viejo."""
    return odoo.api.Environment(env.cr, odoo.SUPERUSER_ID, contexto)


env = entorno()
company = env.ref('base.main_company')
plan = company.chart_template if 'chart_template' in company._fields else False

if plan == 'pe':
    print('[peru] La base ya tiene la localización Perú; no se cambia nada.')
elif plan:
    raise SystemExit(f'[peru] La empresa ya tiene el plan contable "{plan}" y Odoo no permite '
                     'cambiarlo. Cree una base nueva.')
else:
    # 1. Idioma Español (Perú).
    es_pe = env['res.lang'].with_context(active_test=False).search([('code', '=', 'es_PE')])
    env['base.language.install'].create({'lang_ids': [(6, 0, es_pe.ids)]}).lang_install()

    # 2. Empresa peruana: país Perú y moneda Sol (PEN), antes de instalar Facturación.
    pen = env.ref('base.PEN')
    pen.active = True
    company.write({
        'name': os.environ.get('EMPRESA_NOMBRE') or 'Mi Empresa SAC',
        'country_id': env.ref('base.pe').id,
        'currency_id': pen.id,
    })
    company.partner_id.write({'lang': 'es_PE', 'tz': 'America/Lima'})
    # Cada documento se imprime en el idioma del cliente: los contactos nuevos, en español.
    env['ir.default'].set('res.partner', 'lang', 'es_PE')

    # 3. Administrador en español, hora de Lima y contraseña propia.
    admin = env.ref('base.user_admin')
    admin.write({'lang': 'es_PE', 'tz': 'America/Lima'})
    if os.environ.get('ODOO_ADMIN_PASSWORD'):
        admin.password = os.environ['ODOO_ADMIN_PASSWORD']
    if os.environ.get('ODOO_REPORT_URL'):
        # wkhtmltopdf corre dentro del contenedor: con la URL del navegador (localhost:8070)
        # no encuentra los estilos y el PDF sale sin formato (incidencia 12).
        env['ir.config_parameter'].set_param('report.url', os.environ['ODOO_REPORT_URL'])
    env.cr.commit()  # el shell de Odoo descarta lo que no se confirma

    # 4. Ventas, Facturación y Perú - Contabilidad: PCGE, IGV 18 %, RUC/DNI, tipos de comprobante.
    env['ir.module.module'].search([('name', 'in', MODULOS)]).button_immediate_install()
    env.cr.commit()

    env = entorno(lang='es_PE')
    company = env.ref('base.main_company')
    if os.environ.get('EMPRESA_RUC'):
        company.partner_id.write({
            'l10n_latam_identification_type_id': env.ref('l10n_pe.it_RUC').id,
            'vat': os.environ['EMPRESA_RUC'],
        })
    env.cr.commit()

    igv = company.account_sale_tax_id
    print(f'[peru] Listo: {company.name} | plan {company.chart_template} | moneda {company.currency_id.name} '
          f'| impuesto de venta {igv.name} ({igv.amount:g} %) | módulos {", ".join(MODULOS)}')
