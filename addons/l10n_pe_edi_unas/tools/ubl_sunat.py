# -*- coding: utf-8 -*-
"""Correcciones al XML UBL 2.1 que genera pe_edi_sunat, sin tocar su código.

Funciones puras sobre un árbol lxml (no usan Odoo), para poder probarlas aparte.
El modelo account.move de este módulo las aplica entre la generación del addon y
la firma final:

    XML del addon -> quitar_firma -> corregir_catalogo_05 -> aplicar_forma_pago
                  -> (firma con el mismo firmador del addon) -> serializar_ascii
"""
from lxml import etree

CAC = "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
CBC = "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
EXT = "urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2"

# Catálogo 05 de SUNAT (Códigos de tipos de tributos): código -> (nombre, código internacional).
# El addon pone "OTH" a todo lo que no es IGV/IVAP/gratuito; SUNAT pide estos valores.
CATALOGO_05 = {
    '1000': ('IGV', 'VAT'),
    '1016': ('IVAP', 'VAT'),
    '2000': ('ISC', 'EXC'),
    '7152': ('ICBPER', 'OTH'),
    '9995': ('EXP', 'FRE'),
    '9996': ('GRA', 'FRE'),
    '9997': ('EXO', 'VAT'),
    '9998': ('INA', 'FRE'),
    '9999': ('OTROS', 'OTH'),
}

# Catálogo 51 (tipo de operación) y Catálogo 52 (leyendas).
OPERACION_VENTA_INTERNA = '0101'
OPERACION_SUJETA_DETRACCION = '1001'
LEYENDA_DETRACCION = ('2006', 'Operación sujeta a detracción')
LEYENDA_GRATUITA = ('1002', 'TRANSFERENCIA GRATUITA DE UN BIEN Y/O SERVICIO PRESTADO GRATUITAMENTE')
# Catálogo 59 (medios de pago): 001 = Depósito en cuenta.
MEDIO_PAGO_DEPOSITO = '001'
# Catálogo 53 (cargos, descuentos y otras deducciones): 62 = Retención del IGV.
CODIGO_RETENCION_IGV = '62'

CABECERA_ISO_8859_1 = b"<?xml version='1.0' encoding='ISO-8859-1' standalone='no'?>\n"


def parser_seguro():
    """Parser sin entidades externas ni red (el XML viene de la base, pero no se confía)."""
    return etree.XMLParser(resolve_entities=False, no_network=True, remove_blank_text=False)


def leer(xml_bytes):
    return etree.fromstring(xml_bytes, parser=parser_seguro())


def _cbc(nombre):
    return '{%s}%s' % (CBC, nombre)


def _cac(nombre):
    return '{%s}%s' % (CAC, nombre)


def _nuevo(padre, etiqueta, texto=None, **atributos):
    """SubElement que hereda los prefijos del documento (cac:, cbc:) en vez de crear ns0:."""
    elemento = etree.SubElement(padre, etiqueta)
    if texto is not None:
        elemento.text = texto
    for clave, valor in atributos.items():
        elemento.set(clave, valor)
    return elemento


def quitar_firma(root):
    """Deja vacío ext:ExtensionContent para volver a firmar después de corregir."""
    contenido = root.find('{%s}UBLExtensions/{%s}UBLExtension/{%s}ExtensionContent' % (EXT, EXT, EXT))
    if contenido is None:
        raise ValueError("El XML no tiene ext:ExtensionContent: no es un comprobante del addon.")
    for hijo in list(contenido):
        contenido.remove(hijo)
    contenido.text = None
    return root


def corregir_catalogo_05(root):
    """Pone el TaxTypeCode y el nombre que dice el Catálogo 05. Devuelve cuántos cambió."""
    cambios = 0
    for esquema in root.iter(_cac('TaxScheme')):
        codigo = esquema.findtext(_cbc('ID'))
        if codigo not in CATALOGO_05:
            continue
        nombre, tipo = CATALOGO_05[codigo]
        for etiqueta, valor in (('Name', nombre), ('TaxTypeCode', tipo)):
            nodo = esquema.find(_cbc(etiqueta))
            if nodo is not None and nodo.text != valor:
                nodo.text = valor
                cambios += 1
    return cambios


def _importe(valor):
    return '%.2f' % valor


def aplicar_forma_pago(root, moneda, cuotas, detraccion=None):
    """Reemplaza la forma de pago "Contado" fija del addon (R.S. 193-2020/SUNAT).

    :param moneda: código ISO de la moneda del comprobante (PEN, USD).
    :param cuotas: lista de (fecha, importe) con fecha posterior a la emisión. Vacía = Contado.
        Los importes ya deben venir sin la detracción (monto neto pendiente de pago).
    :param detraccion: None, o dict con codigo (Catálogo 54), porcentaje, importe_pen y cuenta
        (cuenta del Banco de la Nación del emisor).
    """
    actuales = root.findall(_cac('PaymentTerms'))
    if not actuales:
        raise ValueError("El XML no tiene cac:PaymentTerms: no se puede fijar la forma de pago.")
    posicion = root.index(actuales[0])
    for nodo in actuales:
        root.remove(nodo)

    nuevos = []
    if detraccion:
        medio = _nuevo(root, _cac('PaymentMeans'))
        _nuevo(medio, _cbc('ID'), 'Detraccion')
        _nuevo(medio, _cbc('PaymentMeansCode'), MEDIO_PAGO_DEPOSITO, listAgencyName='PE:SUNAT',
               listName='Medio de pago', listURI='urn:pe:gob:sunat:cpe:see:gem:catalogos:catalogo59')
        cuenta = _nuevo(medio, _cac('PayeeFinancialAccount'))
        _nuevo(cuenta, _cbc('ID'), detraccion['cuenta'])
        nuevos.append(medio)

        termino = _nuevo(root, _cac('PaymentTerms'))
        _nuevo(termino, _cbc('ID'), 'Detraccion')
        _nuevo(termino, _cbc('PaymentMeansID'), detraccion['codigo'], schemeName='Codigo de detraccion',
               schemeAgencyName='PE:SUNAT', schemeURI='urn:pe:gob:sunat:cpe:see:gem:catalogos:catalogo54')
        _nuevo(termino, _cbc('PaymentPercent'), _importe(detraccion['porcentaje']))
        # SUNAT exige el monto de la detracción en soles, aunque la factura sea en otra moneda.
        _nuevo(termino, _cbc('Amount'), _importe(detraccion['importe_pen']), currencyID='PEN')
        nuevos.append(termino)

    forma = _nuevo(root, _cac('PaymentTerms'))
    _nuevo(forma, _cbc('ID'), 'FormaPago')
    if cuotas:
        _nuevo(forma, _cbc('PaymentMeansID'), 'Credito')
        _nuevo(forma, _cbc('Amount'), _importe(sum(importe for _fecha, importe in cuotas)), currencyID=moneda)
        nuevos.append(forma)
        for numero, (fecha, importe) in enumerate(cuotas, start=1):
            cuota = _nuevo(root, _cac('PaymentTerms'))
            _nuevo(cuota, _cbc('ID'), 'FormaPago')
            _nuevo(cuota, _cbc('PaymentMeansID'), 'Cuota%03d' % numero)
            _nuevo(cuota, _cbc('Amount'), _importe(importe), currencyID=moneda)
            _nuevo(cuota, _cbc('PaymentDueDate'), fecha.isoformat())
            nuevos.append(cuota)
    else:
        _nuevo(forma, _cbc('PaymentMeansID'), 'Contado')
        nuevos.append(forma)

    # Orden del esquema UBL: PaymentMeans y luego PaymentTerms, donde estaba el del addon.
    for desplazamiento, nodo in enumerate(nuevos):
        root.insert(posicion + desplazamiento, nodo)
    return root


def aplicar_retencion(root, moneda, retencion):
    """Retención del IGV que hará el cliente (agente de retención): cac:AllowanceCharge con el
    código 62 del Catálogo 53, la tasa, el monto y la base. Va después de la forma de pago y
    antes de cac:TaxTotal (orden del esquema UBL). El monto neto pendiente de las cuotas ya
    debe venir sin la retención (R.S. 193-2020/SUNAT).

    :param retencion: dict con tasa (0.03), importe y base, en la moneda del comprobante.
    """
    if any(codigo.text == CODIGO_RETENCION_IGV for codigo in root.iter(_cbc('AllowanceChargeReasonCode'))):
        return root
    cargo = _nuevo(root, _cac('AllowanceCharge'))
    _nuevo(cargo, _cbc('ChargeIndicator'), 'false')
    _nuevo(cargo, _cbc('AllowanceChargeReasonCode'), CODIGO_RETENCION_IGV, listAgencyName='PE:SUNAT',
           listName='Cargo/descuento', listURI='urn:pe:gob:sunat:cpe:see:gem:catalogos:catalogo53')
    _nuevo(cargo, _cbc('MultiplierFactorNumeric'), '%.2f' % retencion['tasa'])
    _nuevo(cargo, _cbc('Amount'), _importe(retencion['importe']), currencyID=moneda)
    _nuevo(cargo, _cbc('BaseAmount'), _importe(retencion['base']), currencyID=moneda)
    root.find(_cac('TaxTotal')).addprevious(cargo)
    return root


def marcar_detraccion(root):
    """Tipo de operación 1001 (Catálogo 51) y leyenda 2006 (Catálogo 52)."""
    tipo = root.find(_cbc('InvoiceTypeCode'))
    if tipo is None:
        raise ValueError("Solo una factura (Invoice) puede ser operación sujeta a detracción.")
    tipo.set('listID', OPERACION_SUJETA_DETRACCION)
    notas = root.findall(_cbc('Note'))
    if any(nota.get('languageLocaleID') == LEYENDA_DETRACCION[0] for nota in notas):
        return root
    leyenda = _nuevo(root, _cbc('Note'), LEYENDA_DETRACCION[1], languageLocaleID=LEYENDA_DETRACCION[0])
    ancla = notas[-1] if notas else tipo
    ancla.addnext(leyenda)
    return root


def aplicar_gratuitas(root, lineas):
    """Transferencia gratuita (bonificación): Catálogo 05 código 9996, Catálogo 07 código 21.

    En Odoo la línea gratuita se registra con su precio normal, descuento del 100 % y el
    impuesto "0% Gra": su subtotal es 0 y no suma al total. SUNAT pide además el valor
    referencial (lo que costaría la venta):
      * cbc:LineExtensionAmount y TaxableAmount = cantidad x valor referencial unitario;
      * PricingReference con PriceTypeCode 02 (Catálogo 16: valor referencial en operaciones
        no onerosas) y cac:Price en 0;
      * leyenda 1002 (Catálogo 52) y la base gratuita en el TaxTotal de la cabecera.

    :param lineas: {número de línea del XML (cbc:ID): (valor referencial unitario, cantidad)}.
    """
    if not lineas:
        return root
    total_referencial = 0.0
    for linea in root:
        if etree.QName(linea).localname not in ('InvoiceLine', 'CreditNoteLine', 'DebitNoteLine'):
            continue
        numero = int(linea.findtext(_cbc('ID')))
        if numero not in lineas:
            continue
        unitario, cantidad = lineas[numero]
        referencial = round(unitario * cantidad, 2)
        total_referencial += referencial
        linea.find(_cbc('LineExtensionAmount')).text = _importe(referencial)
        precio_ref = linea.find('%s/%s' % (_cac('PricingReference'), _cac('AlternativeConditionPrice')))
        precio_ref.find(_cbc('PriceAmount')).text = _importe(unitario)
        precio_ref.find(_cbc('PriceTypeCode')).text = '02'
        for base in linea.iter(_cbc('TaxableAmount')):
            base.text = _importe(referencial)
        linea.find('%s/%s' % (_cac('Price'), _cbc('PriceAmount'))).text = _importe(0)

    for subtotal in root.findall('%s/%s' % (_cac('TaxTotal'), _cac('TaxSubtotal'))):
        if subtotal.findtext('.//%s/%s' % (_cac('TaxScheme'), _cbc('ID'))) == '9996':
            subtotal.find(_cbc('TaxableAmount')).text = _importe(total_referencial)

    notas = root.findall(_cbc('Note'))
    if not any(nota.get('languageLocaleID') == LEYENDA_GRATUITA[0] for nota in notas):
        leyenda = _nuevo(root, _cbc('Note'), LEYENDA_GRATUITA[1], languageLocaleID=LEYENDA_GRATUITA[0])
        notas[-1].addnext(leyenda)
    return root


def completar_lineas_guia(root):
    """En UBL 2.1 cada cac:DespatchLine exige cac:OrderLineReference antes de cac:Item; el
    addon no lo pone y el OSE rechaza la guía con 0306 (no cumple el esquema). Devuelve cuántas
    líneas completó."""
    completadas = 0
    for linea in root.findall(_cac('DespatchLine')):
        if linea.find(_cac('OrderLineReference')) is not None:
            continue
        referencia = _nuevo(linea, _cac('OrderLineReference'))
        _nuevo(referencia, _cbc('LineID'), linea.findtext(_cbc('ID')))
        linea.find(_cac('Item')).addprevious(referencia)
        completadas += 1
    return completadas


def ajustar_guia_gre_2_0(root, hora, apellidos_conductor=None, licencia_conductor=None):
    """Lleva la guía del addon (estructura del formato antiguo) al formato GRE remitente 2.0
    de SUNAT (CustomizationID 2.0):

    * cbc:IssueTime después de cbc:IssueDate: sin ella el OSE responde 3437;
    * cac:Shipment/cbc:ID = SUNAT_Envio;
    * ubigeos de partida y llegada con su catálogo (PE:INEI, Ubigeos);
    * conductor: apellidos (cbc:FamilyName), cargo "Principal" y licencia de conducir;
    * placa del vehículo en cac:TransportHandlingUnit/cac:TransportEquipment (formato 2.0), no
      en cac:TransportMeans/cac:RoadTransport (formato 1.0).
    """
    if root.find(_cbc('IssueTime')) is None:
        root.find(_cbc('IssueDate')).addnext(_nuevo(root, _cbc('IssueTime'), hora))

    envio = root.find(_cac('Shipment'))
    if envio is None:
        return root
    envio.find(_cbc('ID')).text = 'SUNAT_Envio'
    for ruta in ('%s/%s/%s' % (_cac('Delivery'), _cac('DeliveryAddress'), _cbc('ID')),
                 '%s/%s/%s/%s' % (_cac('Delivery'), _cac('Despatch'), _cac('DespatchAddress'), _cbc('ID'))):
        ubigeo = envio.find(ruta)
        if ubigeo is not None:
            ubigeo.set('schemeAgencyName', 'PE:INEI')
            ubigeo.set('schemeName', 'Ubigeos')

    etapa = envio.find(_cac('ShipmentStage'))
    modalidad = etapa.find(_cbc('TransportModeCode')) if etapa is not None else None
    if modalidad is not None:
        modalidad.set('listURI', 'urn:pe:gob:sunat:cpe:see:gem:catalogos:catalogo18')

    conductor = etapa.find(_cac('DriverPerson')) if etapa is not None else None
    if conductor is not None:
        documento = conductor.find(_cbc('ID'))
        documento.set('schemeName', 'Documento de Identidad')
        documento.set('schemeAgencyName', 'PE:SUNAT')
        documento.set('schemeURI', 'urn:pe:gob:sunat:cpe:see:gem:catalogos:catalogo06')
        ancla = conductor.find(_cbc('FirstName'))
        if conductor.find(_cbc('FamilyName')) is None:
            familia = _nuevo(conductor, _cbc('FamilyName'), apellidos_conductor or '-')
            ancla.addnext(familia)
            ancla = familia
        if conductor.find(_cbc('JobTitle')) is None:
            cargo = _nuevo(conductor, _cbc('JobTitle'), 'Principal')
            ancla.addnext(cargo)
        if licencia_conductor and conductor.find(_cac('IdentityDocumentReference')) is None:
            licencia = _nuevo(conductor, _cac('IdentityDocumentReference'))
            _nuevo(licencia, _cbc('ID'), licencia_conductor)

    medio = etapa.find(_cac('TransportMeans')) if etapa is not None else None
    placa = medio.findtext('%s/%s' % (_cac('RoadTransport'), _cbc('LicensePlateID'))) if medio is not None else None
    if medio is not None:
        etapa.remove(medio)
    if placa and envio.find(_cac('TransportHandlingUnit')) is None:
        unidad = _nuevo(envio, _cac('TransportHandlingUnit'))
        _nuevo(_nuevo(unidad, _cac('TransportEquipment')), _cbc('ID'), placa)
        envio.find(_cac('Delivery')).addnext(unidad)
    return root


def serializar_ascii(root):
    """Bytes finales: solo ASCII, con tildes como referencias numéricas (&#225;).

    El validador del OSE-demo de Nubefact rechaza con 2335 el mismo XML en UTF-8 con tildes
    directas. La firma no cambia: se calcula sobre la forma canónica C14N, que es idéntica
    escriba la "á" como byte UTF-8 o como &#225;. La cabecera ISO-8859-1 es verdadera porque
    ASCII es un subconjunto de ISO-8859-1.
    """
    return CABECERA_ISO_8859_1 + etree.tostring(root, encoding='ascii')
