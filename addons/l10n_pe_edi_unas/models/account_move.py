# -*- coding: utf-8 -*-
import base64
from collections import defaultdict

from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.pe_edi_sunat.tools import qr_helper, xml_signer
from odoo.addons.pe_edi_sunat.tools.numbers_to_words import amount_to_words

from ..tools import ubl_sunat
from .seguridad import _exigir_usuario_sunat


ZONA_PERU = 'America/Lima'
# Régimen de retenciones del IGV (R.S. 037-2002/SUNAT): 3 % sobre operaciones mayores a S/ 700.
TASA_RETENCION = 0.03
MINIMO_RETENCION_PEN = 700.0


class AccountMove(models.Model):
    _inherit = 'account.move'

    l10n_pe_edi_state = fields.Selection(
        selection_add=[('cancelled', 'Anulado (baja aceptada por SUNAT)')],
        ondelete={'cancelled': lambda moves: moves.write({'l10n_pe_edi_state': 'accepted'})})
    l10n_pe_edi_forma_pago = fields.Selection(
        [('contado', 'Contado'), ('credito', 'Crédito')],
        string="Forma de pago SUNAT", compute='_compute_l10n_pe_edi_forma_pago', store=True,
        help="Cómo se declara a SUNAT (R.S. 193-2020/SUNAT): Crédito si alguna cuota del plazo de "
             "pago vence después de la fecha de emisión.")

    @api.depends('invoice_date', 'line_ids.date_maturity', 'line_ids.display_type')
    def _compute_l10n_pe_edi_forma_pago(self):
        for move in self:
            move.l10n_pe_edi_forma_pago = 'credito' if move._l10n_pe_edi_unas_cuotas_brutas() else 'contado'

    # ------------------------------------------------------------------
    # Datos para el XML
    # ------------------------------------------------------------------
    def _l10n_pe_edi_unas_cuotas_brutas(self):
        """[(fecha, importe)] de las cuotas que vencen después de la emisión, en la moneda
        del comprobante. Lo que vence el mismo día de emisión se paga al contado."""
        self.ensure_one()
        if not self.invoice_date or not self.is_sale_document(include_receipts=False):
            return []
        por_fecha = defaultdict(float)
        for linea in self.line_ids:
            if (linea.display_type == 'payment_term' and linea.date_maturity
                    and linea.date_maturity > self.invoice_date):
                por_fecha[linea.date_maturity] += abs(linea.amount_currency)
        return sorted(por_fecha.items())

    def _l10n_pe_edi_unas_detraccion(self):
        """Detracción que calculó l10n_pe_accounting_pro, en el formato de ubl_sunat, o None.
        Se lee con sudo(): ese modelo solo lo ve el Contador y quien emite puede no serlo."""
        self.ensure_one()
        detraccion = self.sudo().l10n_pe_detraction_ids[:1]
        if not detraccion or self.move_type != 'out_invoice':
            return None
        cuenta = self.company_id.sudo().l10n_pe_detraction_bank_account_id
        if not cuenta:
            raise UserError(self.env._(
                "La factura está sujeta a detracción (%(categoria)s) y SUNAT exige la cuenta del Banco de "
                "la Nación del emisor. Configúrala en Ajustes > Contabilidad Perú > Detracciones.",
                categoria=detraccion.category_id.display_name))
        pen = self.env.ref('base.PEN')
        importe_pen = self.currency_id._convert(
            detraccion.detraction_amount, pen, self.company_id, self.invoice_date)
        return {
            'codigo': detraccion.category_id.code,
            'porcentaje': detraccion.percentage,
            'importe_pen': importe_pen,
            'importe_documento': detraccion.detraction_amount,
            'cuenta': cuenta.acc_number,
        }

    def _l10n_pe_edi_unas_lineas_gratuitas(self):
        """{número de línea en el XML: (valor referencial unitario, cantidad)} de las líneas con
        impuesto gratuito (9996) y subtotal 0. Se numeran igual que el addon: líneas de producto
        en el orden de la factura, desde 1."""
        self.ensure_one()
        lineas = self.invoice_line_ids.filtered(lambda l: l.display_type == 'product')
        gratuitas = {}
        for numero, linea in enumerate(lineas, start=1):
            if (linea.tax_ids[:1].l10n_pe_edi_tax_code == '9996'
                    and self.currency_id.is_zero(linea.price_subtotal) and linea.price_unit):
                gratuitas[numero] = (linea.price_unit, linea.quantity)
        return gratuitas

    def _l10n_pe_edi_unas_retencion(self, detraccion):
        """Retención del IGV que hará el cliente, o None (régimen de retenciones, R.S. 037-2002/SUNAT):
        el cliente es agente de retención (dato de l10n_pe_accounting_pro), el importe de la
        operación supera S/ 700 y la operación no está sujeta a detracción (si lo está, no se
        retiene). Tasa: 3 % del importe total, en la moneda del comprobante."""
        self.ensure_one()
        cliente = self.partner_id.commercial_partner_id
        if (detraccion or self.move_type != 'out_invoice' or self.l10n_latam_document_type_id.code != '01'
                or not cliente.l10n_pe_is_withholding_agent):
            return None
        total_pen = self.currency_id._convert(self.amount_total, self.env.ref('base.PEN'), self.company_id,
                                              self.invoice_date or fields.Date.context_today(self))
        if total_pen <= MINIMO_RETENCION_PEN:
            return None
        return {'tasa': TASA_RETENCION, 'base': self.amount_total,
                'importe': self.currency_id.round(self.amount_total * TASA_RETENCION)}

    def _l10n_pe_edi_unas_cuotas_netas(self, detraccion, retencion=None):
        """Cuotas con la detracción y la retención descontadas: SUNAT pide el monto neto pendiente
        de pago. Se descuentan desde la primera cuota (el cliente deposita o retiene al pagar)."""
        cuotas = self._l10n_pe_edi_unas_cuotas_brutas()
        por_descontar = ((detraccion['importe_documento'] if detraccion else 0.0)
                         + (retencion['importe'] if retencion else 0.0))
        netas = []
        for fecha, importe in cuotas:
            descuento = min(importe, por_descontar)
            por_descontar -= descuento
            neto = self.currency_id.round(importe - descuento)
            if not self.currency_id.is_zero(neto):
                netas.append((fecha, neto))
        return netas

    # ------------------------------------------------------------------
    # Extensión del flujo del addon
    # ------------------------------------------------------------------
    def _l10n_pe_edi_generate_and_sign(self):
        """El addon genera y firma; este plugin corrige el XML y lo vuelve a firmar con el
        mismo firmador y certificado. No se copia ni se modifica el código del addon."""
        if self.l10n_pe_edi_is_required and not self.l10n_pe_edi_issue_time:
            # El addon usa la zona del usuario; si no tiene (cron, consola, API) sale la hora
            # UTC: 5 horas adelantada y a veces con fecha de mañana. En Perú, hora de Lima.
            ahora = fields.Datetime.context_timestamp(
                self.with_context(tz=self.env.user.tz or ZONA_PERU), fields.Datetime.now())
            self.l10n_pe_edi_issue_time = ahora.strftime('%H:%M:%S')
        resultado = super()._l10n_pe_edi_generate_and_sign()
        self._l10n_pe_edi_unas_corregir_xml()
        return resultado

    def _l10n_pe_edi_unas_corregir_xml(self):
        self.ensure_one()
        root = ubl_sunat.leer(base64.b64decode(self.l10n_pe_edi_xml_file))
        ubl_sunat.quitar_firma(root)

        cambios = ['Catálogo 05: %d valores corregidos' % ubl_sunat.corregir_catalogo_05(root)]
        gratuitas = self._l10n_pe_edi_unas_lineas_gratuitas()
        if gratuitas:
            ubl_sunat.aplicar_gratuitas(root, gratuitas)
            cambios.append('%d línea(s) gratuita(s)' % len(gratuitas))
        if root.tag.endswith('}Invoice') and self.l10n_latam_document_type_id.code == '01':
            detraccion = self._l10n_pe_edi_unas_detraccion()
            if detraccion:
                ubl_sunat.marcar_detraccion(root)
                cambios.append('detracción %s %.2f%%' % (detraccion['codigo'], detraccion['porcentaje']))
            retencion = self._l10n_pe_edi_unas_retencion(detraccion)
            cuotas = self._l10n_pe_edi_unas_cuotas_netas(detraccion, retencion)
            ubl_sunat.aplicar_forma_pago(root, self.currency_id.name, cuotas, detraccion)
            cambios.append('forma de pago %s' % ('Crédito, %d cuota(s)' % len(cuotas) if cuotas else 'Contado'))
            if retencion:
                ubl_sunat.aplicar_retencion(root, self.currency_id.name, retencion)
                cambios.append('retención del IGV %.2f' % retencion['importe'])

        certificado = self.company_id.l10n_pe_edi_certificate_id
        llave, x509 = certificado.get_private_key_and_certificate()
        xml_signer.sign_ubl_document(root, llave, x509)
        digest = xml_signer.get_signature_digest(root)

        # El QR del addon termina en el hash: solo cambia ese último campo.
        datos_qr = '%s|%s' % ((self.l10n_pe_edi_qr_data or '').rsplit('|', 1)[0], digest)
        self.write({
            'l10n_pe_edi_xml_file': base64.b64encode(ubl_sunat.serializar_ascii(root)),
            'l10n_pe_edi_hash': digest,
            'l10n_pe_edi_qr_data': datos_qr,
            'l10n_pe_edi_qr_image': qr_helper.build_qr_png_base64(datos_qr),
        })
        self.env['pe.edi.log'].create_log(
            self, 'generate', True, 'Plugin UNAS: %s. XML en ASCII, firmado de nuevo.' % '; '.join(cambios))

    # ------------------------------------------------------------------
    # Representación impresa (PDF)
    # ------------------------------------------------------------------
    def _l10n_pe_edi_unas_datos_impresion(self):
        """Lo que el PDF muestra además de lo del addon: forma de pago y cuotas (R.S. 193-2020),
        detracción con la cuenta del Banco de la Nación, valor referencial de las gratuitas e
        importe en letras. Los mismos datos que van en el XML."""
        self.ensure_one()
        datos = {'hora': self.l10n_pe_edi_issue_time, 'cuotas': [], 'pendiente': 0.0,
                 'detraccion': None, 'retencion': None, 'gratuitas': 0.0, 'soles': self.env.ref('base.PEN'),
                 'letras': amount_to_words(self.amount_total, self.currency_id.name)}
        es_factura = self.l10n_latam_document_type_id.code == '01'
        detraccion = self._l10n_pe_edi_unas_detraccion_impresion() if es_factura else None
        if es_factura:
            datos['retencion'] = self._l10n_pe_edi_unas_retencion(detraccion)
            cuotas = self._l10n_pe_edi_unas_cuotas_netas(detraccion, datos['retencion'])
            datos['cuotas'] = [(numero, fecha, importe) for numero, (fecha, importe) in enumerate(cuotas, 1)]
            datos['pendiente'] = sum(importe for _fecha, importe in cuotas)
        datos['forma_pago'] = 'Crédito' if datos['cuotas'] else 'Contado'
        if detraccion:
            categoria = self.sudo().l10n_pe_detraction_ids[:1].category_id
            datos['detraccion'] = dict(detraccion, nombre=categoria.name)
        datos['gratuitas'] = sum(round(unitario * cantidad, 2) for unitario, cantidad
                                 in self._l10n_pe_edi_unas_lineas_gratuitas().values())
        return datos

    def _l10n_pe_edi_unas_detraccion_impresion(self):
        """Como _l10n_pe_edi_unas_detraccion, pero sin error si falta la cuenta: el PDF se puede
        imprimir aunque el XML todavía no se pueda generar."""
        try:
            return self._l10n_pe_edi_unas_detraccion()
        except UserError:
            return None

    # ------------------------------------------------------------------
    # Series propias para notas de crédito y débito
    # ------------------------------------------------------------------
    def _l10n_pe_edi_unas_tipo_nota(self):
        """'nc', 'nd' o False según el comprobante."""
        if self.move_type in ('out_refund', 'in_refund'):
            return 'nc'
        if self.debit_origin_id:
            return 'nd'
        return False

    def _l10n_pe_edi_unas_serie_nota(self):
        tipo = self._l10n_pe_edi_unas_tipo_nota()
        if not tipo or self.company_id.account_fiscal_country_id.code != 'PE':
            return False
        return self.journal_id['l10n_pe_edi_series_%s' % tipo]

    def _get_starting_sequence(self):
        # El addon usa la serie de la factura también para las notas: la primera nota de débito
        # saldría con el mismo número que la primera factura del diario.
        serie = self._l10n_pe_edi_unas_serie_nota()
        if serie and self.journal_id.l10n_latam_use_documents:
            return "%s-00000000" % serie
        return super()._get_starting_sequence()

    def _get_last_sequence_domain(self, relaxed=False):
        """Cada serie lleva su propio correlativo: facturas, notas de crédito y notas de débito
        del mismo diario no se mezclan si el diario tiene series para notas."""
        donde, parametros = super()._get_last_sequence_domain(relaxed)
        diario = self.journal_id
        series = [s for s in (diario.l10n_pe_edi_series_nc, diario.l10n_pe_edi_series_nd) if s]
        if not series or self.company_id.account_fiscal_country_id.code != 'PE':
            return donde, parametros
        propia = self._l10n_pe_edi_unas_serie_nota()
        if propia:
            donde += " AND name LIKE %(unas_serie_propia)s"
            parametros['unas_serie_propia'] = propia + '-%'
        else:
            for indice, serie in enumerate(series):
                clave = 'unas_serie_nota_%d' % indice
                donde += " AND name NOT LIKE %%(%s)s" % clave
                parametros[clave] = serie + '-%'
        return donde, parametros

    # ------------------------------------------------------------------
    # Anulación ante SUNAT
    # ------------------------------------------------------------------
    def action_l10n_pe_edi_unas_anular(self):
        """Abre la Comunicación de Baja (facturas) o el Resumen Diario (boletas) del comprobante."""
        self.ensure_one()
        if self.l10n_pe_edi_state != 'accepted':
            raise UserError(self.env._("Solo se anula ante SUNAT un comprobante ya aceptado."))
        tipo = 'RA' if (self.l10n_latam_document_number or '')[:1] == 'F' else 'RC'
        resumen = self.env['l10n_pe_edi_unas.resumen'].create({
            'tipo': tipo, 'company_id': self.company_id.id, 'fecha_referencia': self.invoice_date,
            'move_ids': [(6, 0, self.ids)],
        })
        return {
            'type': 'ir.actions.act_window', 'res_model': resumen._name, 'res_id': resumen.id,
            'view_mode': 'form', 'target': 'current',
        }

    def _l10n_pe_edi_send(self):
        """La clave SOL queda restringida a administradores (ver res_company.py). Quien puede
        enviar (grupo Usuario de Facturación Electrónica) la usa sin poder leerla."""
        _exigir_usuario_sunat(self.env)
        return super(AccountMove, self.sudo())._l10n_pe_edi_send()
