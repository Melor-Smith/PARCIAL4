# -*- coding: utf-8 -*-
"""XML de la Comunicación de Baja (RA) y del Resumen Diario (RC) de SUNAT.

Son documentos de envío asíncrono (sendSummary -> ticket -> getStatus), con la
personalización UBL 2.0 de SUNAT:

* RA (VoidedDocuments, CustomizationID 1.0): da de baja facturas y sus notas ya informadas.
* RC (SummaryDocuments, CustomizationID 1.1): aquí se usa para ANULAR boletas y sus notas
  (estado 3 del Catálogo 19). Las boletas no se dan de baja con RA sino con el resumen.

Funciones puras: reciben diccionarios ya armados por el modelo y devuelven el árbol lxml
listo para firmar con el firmador del addon.
"""
from lxml import etree

from .ubl_sunat import CAC, CBC, EXT

SAC = "urn:sunat:names:specification:ubl:peru:schema:xsd:SunatAggregateComponents-1"
DS = "http://www.w3.org/2000/09/xmldsig#"
RAIZ = {
    'RA': ('VoidedDocuments', "urn:sunat:names:specification:ubl:peru:schema:xsd:VoidedDocuments-1", '1.0'),
    'RC': ('SummaryDocuments', "urn:sunat:names:specification:ubl:peru:schema:xsd:SummaryDocuments-1", '1.1'),
}
# Catálogo 11 (código de tipo de valor de venta) a partir del Catálogo 05 del impuesto.
TIPO_VALOR_VENTA = {'1000': '01', '1016': '01', '9997': '02', '9998': '03', '9995': '04', '9996': '05'}
ESTADO_ANULADO = '3'  # Catálogo 19


def _sub(padre, ns, nombre, texto=None, **atributos):
    nodo = etree.SubElement(padre, '{%s}%s' % (ns, nombre))
    if texto is not None:
        nodo.text = str(texto)
    for clave, valor in atributos.items():
        nodo.set(clave, str(valor))
    return nodo


def _importe(valor):
    return '%.2f' % valor


def _cabecera(tipo, identificador, fecha_referencia, fecha_generacion, ruc, razon_social):
    etiqueta, espacio, version = RAIZ[tipo]
    root = etree.Element('{%s}%s' % (espacio, etiqueta), nsmap={
        None: espacio, 'cac': CAC, 'cbc': CBC, 'ds': DS, 'ext': EXT, 'sac': SAC})
    extension = _sub(_sub(root, EXT, 'UBLExtensions'), EXT, 'UBLExtension')
    _sub(extension, EXT, 'ExtensionContent')
    _sub(root, CBC, 'UBLVersionID', '2.0')
    _sub(root, CBC, 'CustomizationID', version)
    _sub(root, CBC, 'ID', identificador)
    _sub(root, CBC, 'ReferenceDate', fecha_referencia.isoformat())
    _sub(root, CBC, 'IssueDate', fecha_generacion.isoformat())

    firma = _sub(root, CAC, 'Signature')
    _sub(firma, CBC, 'ID', 'IDSignSUNAT')
    firmante = _sub(firma, CAC, 'SignatoryParty')
    _sub(_sub(firmante, CAC, 'PartyIdentification'), CBC, 'ID', ruc)
    _sub(_sub(firmante, CAC, 'PartyName'), CBC, 'Name', razon_social)
    adjunto = _sub(_sub(firma, CAC, 'DigitalSignatureAttachment'), CAC, 'ExternalReference')
    _sub(adjunto, CBC, 'URI', '#SignSUNAT')

    emisor = _sub(root, CAC, 'AccountingSupplierParty')
    _sub(emisor, CBC, 'CustomerAssignedAccountID', ruc)
    _sub(emisor, CBC, 'AdditionalAccountID', '6')
    entidad = _sub(_sub(emisor, CAC, 'Party'), CAC, 'PartyLegalEntity')
    _sub(entidad, CBC, 'RegistrationName', razon_social)
    return root


def comunicacion_baja(identificador, fecha_referencia, fecha_generacion, ruc, razon_social, lineas):
    """:param lineas: [{'tipo': '01', 'serie': 'F001', 'numero': 7, 'motivo': '...'}]"""
    root = _cabecera('RA', identificador, fecha_referencia, fecha_generacion, ruc, razon_social)
    for numero_linea, linea in enumerate(lineas, start=1):
        nodo = _sub(root, SAC, 'VoidedDocumentsLine')
        _sub(nodo, CBC, 'LineID', numero_linea)
        _sub(nodo, CBC, 'DocumentTypeCode', linea['tipo'])
        _sub(nodo, SAC, 'DocumentSerialID', linea['serie'])
        _sub(nodo, SAC, 'DocumentNumberID', int(linea['numero']))
        _sub(nodo, SAC, 'VoidReasonDescription', linea['motivo'])
    return root


def resumen_diario(identificador, fecha_referencia, fecha_generacion, ruc, razon_social, lineas):
    """:param lineas: [{'tipo': '03', 'numero': 'B001-00000001', 'cliente_doc': '12345678',
        'cliente_tipo': '1', 'moneda': 'PEN', 'total': 59.0, 'igv': 9.0,
        'valores': {'01': 50.0}, 'referencia': None | ('B001-00000001', '03'),
        'estado': '3'}]"""
    root = _cabecera('RC', identificador, fecha_referencia, fecha_generacion, ruc, razon_social)
    for numero_linea, linea in enumerate(lineas, start=1):
        moneda = linea['moneda']
        nodo = _sub(root, SAC, 'SummaryDocumentsLine')
        _sub(nodo, CBC, 'LineID', numero_linea)
        _sub(nodo, CBC, 'DocumentTypeCode', linea['tipo'])
        _sub(nodo, CBC, 'ID', linea['numero'])
        cliente = _sub(nodo, CAC, 'AccountingCustomerParty')
        _sub(cliente, CBC, 'CustomerAssignedAccountID', linea['cliente_doc'])
        _sub(cliente, CBC, 'AdditionalAccountID', linea['cliente_tipo'])
        if linea.get('referencia'):
            referencia = _sub(_sub(nodo, CAC, 'BillingReference'), CAC, 'InvoiceDocumentReference')
            _sub(referencia, CBC, 'ID', linea['referencia'][0])
            _sub(referencia, CBC, 'DocumentTypeCode', linea['referencia'][1])
        _sub(_sub(nodo, CAC, 'Status'), CBC, 'ConditionCode', linea.get('estado', ESTADO_ANULADO))
        _sub(nodo, SAC, 'TotalAmount', _importe(linea['total']), currencyID=moneda)
        for codigo, importe in sorted(linea['valores'].items()):
            pago = _sub(nodo, SAC, 'BillingPayment')
            _sub(pago, CBC, 'PaidAmount', _importe(importe), currencyID=moneda)
            _sub(pago, CBC, 'InstructionID', codigo)
        # El IGV va siempre, aunque sea 0, con su base y su tasa: sin cbc:Percent, SUNAT Beta
        # rechaza el resumen con 2992 "Tasa del tributo faltante para código 1000" (el OSE-demo de
        # Nubefact no lo exigía).
        impuestos = _sub(nodo, CAC, 'TaxTotal')
        _sub(impuestos, CBC, 'TaxAmount', _importe(linea['igv']), currencyID=moneda)
        subtotal = _sub(impuestos, CAC, 'TaxSubtotal')
        _sub(subtotal, CBC, 'TaxableAmount', _importe(linea['valores'].get('01', 0.0)), currencyID=moneda)
        _sub(subtotal, CBC, 'TaxAmount', _importe(linea['igv']), currencyID=moneda)
        categoria = _sub(subtotal, CAC, 'TaxCategory')
        _sub(categoria, CBC, 'Percent', '%.2f' % linea.get('tasa_igv', 18.0))
        esquema = _sub(categoria, CAC, 'TaxScheme')
        _sub(esquema, CBC, 'ID', '1000')
        _sub(esquema, CBC, 'Name', 'IGV')
        _sub(esquema, CBC, 'TaxTypeCode', 'VAT')
    return root
