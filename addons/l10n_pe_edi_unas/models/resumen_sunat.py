# -*- coding: utf-8 -*-
"""Comunicación de Baja (RA) de facturas y anulación de boletas por Resumen Diario (RC).

El addon trae send_summary/get_status en su cliente SOAP pero nunca los usa: para anular solo
ofrece la nota de crédito. Este modelo completa el flujo asíncrono de SUNAT:

    generar y firmar -> sendSummary (devuelve un ticket) -> getStatus(ticket) -> CDR

Cuando SUNAT acepta, los comprobantes quedan "Anulado (baja aceptada)" y se cancelan en Odoo.
SUNAT valida además los plazos y que los comprobantes estén informados: si no se cumplen,
lo dice el CDR y queda registrado aquí.
"""
import base64
import logging
from collections import defaultdict

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

from odoo.addons.pe_edi_sunat.tools import cdr_parser, sunat_soap_client, xml_signer, zip_helper
from odoo.addons.pe_edi_sunat.tools.sunat_soap_client import SunatSoapError

from ..tools import resumenes, ubl_sunat
from .seguridad import _exigir_usuario_sunat

_logger = logging.getLogger(__name__)

TIPOS_RA = ('01', '07', '08')
TIPOS_RC = ('03', '07', '08')
PLAZO_DIAS = 7


class ResumenSunat(models.Model):
    _name = 'l10n_pe_edi_unas.resumen'
    _description = 'Comunicación de Baja / Resumen Diario SUNAT'
    _inherit = ['mail.thread']
    _order = 'id desc'

    name = fields.Char(string="Identificador", readonly=True, copy=False, default='/')
    tipo = fields.Selection([
        ('RA', 'Comunicación de Baja (facturas y sus notas)'),
        ('RC', 'Resumen Diario: anulación de boletas y sus notas'),
    ], required=True, default='RA', tracking=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    fecha_referencia = fields.Date(
        string="Fecha de emisión de los comprobantes", required=True,
        help="SUNAT agrupa en un mismo envío solo comprobantes emitidos en la misma fecha.")
    fecha_generacion = fields.Date(string="Fecha de generación", required=True,
                                   default=fields.Date.context_today, readonly=True)
    motivo = fields.Char(required=True, default="Anulación de la operación")
    move_ids = fields.Many2many('account.move', string="Comprobantes", required=True,
                                domain="[('company_id', '=', company_id), ('l10n_pe_edi_state', '=', 'accepted')]")
    state = fields.Selection([
        ('draft', 'Borrador'), ('generated', 'XML firmado'), ('sent', 'Enviado (con ticket)'),
        ('accepted', 'Aceptado por SUNAT'), ('rejected', 'Rechazado por SUNAT'), ('error', 'Error'),
    ], default='draft', required=True, copy=False, tracking=True)
    xml_file = fields.Binary(string="XML firmado", copy=False, attachment=True)
    xml_filename = fields.Char(copy=False)
    hash = fields.Char(string="Hash (DigestValue)", copy=False)
    ticket = fields.Char(copy=False, tracking=True)
    cdr_file = fields.Binary(string="CDR", copy=False, attachment=True)
    cdr_filename = fields.Char(copy=False)
    cdr_code = fields.Char(string="Código CDR", copy=False)
    cdr_description = fields.Text(string="Descripción CDR", copy=False)
    error_message = fields.Text(copy=False)

    @api.constrains('tipo', 'move_ids', 'fecha_referencia')
    def _check_comprobantes(self):
        for resumen in self:
            permitidos = TIPOS_RA if resumen.tipo == 'RA' else TIPOS_RC
            letra = 'F' if resumen.tipo == 'RA' else 'B'
            for move in resumen.move_ids:
                serie = (move.l10n_latam_document_number or '')[:1]
                if move.l10n_latam_document_type_id.code not in permitidos or serie != letra:
                    raise ValidationError(self.env._(
                        "%(doc)s no puede ir en un(a) %(tipo)s: la Comunicación de Baja es para facturas y sus "
                        "notas (serie F) y el Resumen Diario para boletas y sus notas (serie B).",
                        doc=move.display_name, tipo=dict(self._fields['tipo'].selection)[resumen.tipo]))
                if move.invoice_date != resumen.fecha_referencia:
                    raise ValidationError(self.env._(
                        "%(doc)s se emitió el %(fecha)s: en un mismo envío solo van comprobantes de una "
                        "misma fecha de emisión.", doc=move.display_name, fecha=move.invoice_date))

    # ------------------------------------------------------------------
    # Generación
    # ------------------------------------------------------------------
    def init(self):
        # Ni con dos usuarios a la vez puede repetirse un identificador en la misma empresa.
        self.env.cr.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS l10n_pe_edi_unas_resumen_nombre_unico "
            "ON l10n_pe_edi_unas_resumen (company_id, name) WHERE name IS NOT NULL AND name != '/'")

    def _siguiente_identificador(self):
        """RA-AAAAMMDD-n / RC-AAAAMMDD-n con una secuencia de Odoo (ir.sequence, sin huecos y con
        bloqueo de fila) que vuelve a 1 cada día: un rango de fechas de un solo día por fecha de
        generación. Antes se calculaba "máximo + 1", que dos envíos simultáneos podían repetir."""
        secuencia = self.env['ir.sequence'].sudo().search([
            ('code', '=', 'l10n_pe_edi_unas.resumen.%s' % self.tipo),
            ('company_id', 'in', (self.company_id.id, False))], order='company_id', limit=1)
        if not secuencia:
            raise UserError(self.env._("Falta la secuencia de %s: actualice el módulo l10n_pe_edi_unas.") % self.tipo)
        dia = self.fecha_generacion
        if not secuencia.date_range_ids.filtered(lambda rango: rango.date_from == dia and rango.date_to == dia):
            self.env['ir.sequence.date_range'].sudo().create({
                'sequence_id': secuencia.id, 'date_from': dia, 'date_to': dia, 'number_next': 1})
        # La fecha del prefijo (RA-AAAAMMDD-) también es la de Lima: sin ir_sequence_date, Odoo usa
        # la fecha UTC, que de 19:00 a 24:00 en Lima ya es el día siguiente.
        return secuencia.with_context(ir_sequence_date=dia).next_by_id(sequence_date=dia)

    def _validar_plazo(self):
        """SUNAT recibe la Comunicación de Baja y el Resumen Diario hasta el séptimo día
        calendario siguiente a la emisión de los comprobantes. Fuera de plazo se rechaza: se
        avisa antes de enviar (para anular entonces queda la nota de crédito)."""
        dias = (self.fecha_generacion - self.fecha_referencia).days
        if dias < 0:
            raise UserError(self.env._("La fecha de emisión de los comprobantes no puede ser posterior a hoy."))
        if dias > PLAZO_DIAS:
            raise UserError(self.env._(
                "Fuera de plazo: los comprobantes se emitieron el %(fecha)s, hace %(dias)d días, y SUNAT "
                "solo acepta la baja o el resumen hasta %(plazo)d días calendario después. Para anular, "
                "emita una nota de crédito.", fecha=self.fecha_referencia, dias=dias, plazo=PLAZO_DIAS))

    def _lineas_ra(self):
        lineas = []
        for move in self.move_ids:
            serie, numero = move.l10n_pe_edi_series_number()
            lineas.append({'tipo': move.l10n_latam_document_type_id.code, 'serie': serie,
                           'numero': numero, 'motivo': self.motivo})
        return lineas

    def _lineas_rc(self):
        lineas = []
        for move in self.move_ids:
            valores = defaultdict(float)
            for linea in move.invoice_line_ids.filtered(lambda l: l.display_type == 'product'):
                codigo = linea.tax_ids[:1].l10n_pe_edi_tax_code or '9998'
                valor = (linea.price_unit * linea.quantity if codigo == '9996' else linea.price_subtotal)
                valores[resumenes.TIPO_VALOR_VENTA.get(codigo, '03')] += valor
            cliente = move.partner_id
            origen = move.reversed_entry_id or move.debit_origin_id
            lineas.append({
                'tipo': move.l10n_latam_document_type_id.code,
                'numero': move.l10n_latam_document_number,
                'cliente_doc': (cliente.vat or '').replace('PE', '') or '-',
                'cliente_tipo': cliente.l10n_latam_identification_type_id.l10n_pe_vat_code or '0',
                'moneda': move.currency_id.name,
                'total': move.amount_total,
                'igv': sum(move.line_ids.filtered(
                    lambda l: l.tax_line_id.l10n_pe_edi_tax_code == '1000').mapped(
                    lambda l: abs(l.amount_currency))),
                'valores': dict(valores),
                'tasa_igv': (move.invoice_line_ids.tax_ids.filtered(
                    lambda impuesto: impuesto.l10n_pe_edi_tax_code == '1000')[:1].amount or 18.0),
                'referencia': (origen.l10n_latam_document_number, origen.l10n_latam_document_type_id.code)
                if origen else None,
                'estado': resumenes.ESTADO_ANULADO,
            })
        return lineas

    def action_generar(self):
        for resumen in self:
            resumen._generar()
        return True

    def _generar(self):
        self.ensure_one()
        if self.state not in ('draft', 'error', 'rejected'):
            raise UserError(self.env._("Este envío ya fue generado."))
        company = self.company_id
        certificado = company.l10n_pe_edi_certificate_id
        if not certificado:
            raise UserError(self.env._("Configura el certificado digital de la empresa."))
        if self.name == '/' or self.state == 'rejected':
            # Fecha de generación = hoy en Lima (no la fecha en que se creó el borrador).
            self.fecha_generacion = fields.Date.context_today(
                self.with_context(tz=self.env.user.tz or 'America/Lima'))
            self._validar_plazo()
            self.name = self._siguiente_identificador()
        else:
            self._validar_plazo()
        ruc = company.l10n_pe_edi_get_ruc()
        constructor = resumenes.comunicacion_baja if self.tipo == 'RA' else resumenes.resumen_diario
        lineas = self._lineas_ra() if self.tipo == 'RA' else self._lineas_rc()
        root = constructor(self.name, self.fecha_referencia, self.fecha_generacion, ruc, company.name, lineas)
        llave, x509 = certificado.get_private_key_and_certificate()
        xml_signer.sign_ubl_document(root, llave, x509)
        self.write({
            'state': 'generated',
            'xml_file': base64.b64encode(ubl_sunat.serializar_ascii(root)),
            'xml_filename': '%s-%s.xml' % (ruc, self.name),
            'hash': xml_signer.get_signature_digest(root),
            'error_message': False, 'ticket': False, 'cdr_code': False, 'cdr_description': False,
        })
        self.env['pe.edi.log'].create_log(self, 'cancel', True, 'XML %s generado y firmado.' % self.name)

    # ------------------------------------------------------------------
    # Envío y consulta (credenciales con sudo, como en account_move.py)
    # ------------------------------------------------------------------
    def action_enviar(self):
        _exigir_usuario_sunat(self.env)
        for resumen in self:
            if resumen.state in ('draft', 'error', 'rejected'):
                resumen._generar()
            resumen.sudo()._enviar()
        return True

    def _credenciales(self):
        company = self.company_id
        if not company.l10n_pe_edi_sol_user or not company.l10n_pe_edi_sol_password:
            raise UserError(self.env._("Configura el usuario y la clave SOL de la empresa."))
        return (company.l10n_pe_edi_get_bill_service_url(), company.l10n_pe_edi_get_ruc(),
                company.l10n_pe_edi_sol_user, company.l10n_pe_edi_sol_password)

    def _enviar(self):
        self.ensure_one()
        endpoint, ruc, usuario, clave = self._credenciales()
        nombre_zip = self.xml_filename.replace('.xml', '.zip')
        contenido = zip_helper.zip_single_file(self.xml_filename, base64.b64decode(self.xml_file))
        try:
            ticket = sunat_soap_client.send_summary(endpoint, ruc, usuario, clave, nombre_zip, contenido)
        except SunatSoapError as e:
            self.write({'state': 'error', 'error_message': '%s: %s' % (e.fault_code, e.fault_string)})
            self.env['pe.edi.log'].create_log(self, 'cancel', False, self.error_message)
            raise UserError(self.env._("SUNAT rechazó el envío: %s") % e.fault_string)
        self.write({'state': 'sent', 'ticket': ticket, 'error_message': False})
        self.env['pe.edi.log'].create_log(self, 'cancel', True, 'Enviado %s, ticket %s' % (self.name, ticket))

    def action_consultar(self):
        _exigir_usuario_sunat(self.env)
        for resumen in self:
            resumen.sudo()._consultar()
        return True

    def _consultar(self):
        self.ensure_one()
        if not self.ticket:
            raise UserError(self.env._("Este envío todavía no tiene ticket."))
        endpoint, ruc, usuario, clave = self._credenciales()
        try:
            codigo, cdr_zip = sunat_soap_client.get_status(endpoint, ruc, usuario, clave, self.ticket)
        except SunatSoapError as e:
            self.write({'error_message': '%s: %s' % (e.fault_code, e.fault_string)})
            raise UserError(self.env._("No se pudo consultar el ticket: %s") % e.fault_string)
        if codigo == '98':
            self.message_post(body=self.env._("SUNAT todavía procesa el ticket %s. Consulta en unos minutos.")
                              % self.ticket)
            return
        cdr = cdr_parser.parse_cdr_zip(cdr_zip)
        aceptado = codigo == '0' and cdr['accepted']
        self.write({
            'state': 'accepted' if aceptado else 'rejected',
            'cdr_file': base64.b64encode(cdr_zip) if cdr_zip else False,
            'cdr_filename': self.xml_filename.replace('.xml', '-CDR.zip'),
            'cdr_code': cdr['code'] or codigo,
            'cdr_description': cdr['description'],
        })
        self.env['pe.edi.log'].create_log(self, 'status', aceptado, 'Ticket %s: %s %s' % (
            self.ticket, cdr['code'], cdr['description']))
        if aceptado:
            self._anular_comprobantes()

    def _anular_comprobantes(self):
        for move in self.move_ids:
            move.l10n_pe_edi_state = 'cancelled'
            try:
                with self.env.cr.savepoint():
                    move.button_draft()
                    move.button_cancel()
            except UserError as e:
                # Por ejemplo, si ya tiene pagos conciliados: la baja vale ante SUNAT, pero el
                # asiento se debe revertir a mano.
                move.message_post(body=self.env._(
                    "Baja aceptada por SUNAT (%(id)s), pero no se pudo cancelar en Odoo: %(error)s",
                    id=self.name, error=e))
            move.message_post(body=self.env._("Comprobante anulado ante SUNAT con %s.") % self.name)

    def action_descargar_xml(self):
        return self._descargar('xml_file')

    def action_descargar_cdr(self):
        return self._descargar('cdr_file')

    def _descargar(self, campo):
        self.ensure_one()
        adjunto = self.env['ir.attachment'].search([
            ('res_model', '=', self._name), ('res_id', '=', self.id), ('res_field', '=', campo)], limit=1)
        if not adjunto:
            raise UserError(self.env._("No hay archivo disponible todavía."))
        return {'type': 'ir.actions.act_url', 'url': '/web/content/%d?download=true' % adjunto.id,
                'target': 'self'}
