#!/usr/bin/env python3
"""Valida un comprobante electrónico firmado antes de enviarlo a SUNAT o a un OSE.

    docker compose exec -T odoo python3 /mnt/scripts/validar_comprobante.py < factura.xml

Revisa, sin conectarse a internet:
  1. Codificación: solo ASCII con cabecera ISO-8859-1 (lo que acepta el OSE-demo de Nubefact).
  2. Esquema XSD de UBL 2.1 (OASIS) según el tipo: Invoice, CreditNote o DebitNote.
  3. Firma XMLDSig: SignatureValue con la llave pública del certificado incluido y DigestValue
     recalculado sin la firma (transformada enveloped, C14N inclusiva).
Y muestra un resumen: número, tipo de operación, total, forma de pago, detracción y hash.
Termina con código 1 si algo falla. Solo necesita lxml y cryptography (vienen en la imagen de Odoo).
"""
import base64
import hashlib
import sys
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from lxml import etree

XSD = Path(__file__).resolve().parent / 'xsd' / 'maindoc'
ESQUEMAS = {'Invoice': 'UBL-Invoice-2.1.xsd', 'CreditNote': 'UBL-CreditNote-2.1.xsd',
            'DebitNote': 'UBL-DebitNote-2.1.xsd', 'DespatchAdvice': 'UBL-DespatchAdvice-2.1.xsd'}
# Comunicación de Baja y Resumen Diario: su XSD es propio de SUNAT y no está en este repositorio.
SIN_XSD = ('VoidedDocuments', 'SummaryDocuments')
NS = {
    'cac': 'urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2',
    'cbc': 'urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2',
    'ds': 'http://www.w3.org/2000/09/xmldsig#',
}


def parser():
    return etree.XMLParser(resolve_entities=False, no_network=True)


def revisar_codificacion(xml):
    if not xml.startswith(b"<?xml version='1.0' encoding='ISO-8859-1'"):
        return False, 'la cabecera no es ISO-8859-1'
    no_ascii = sum(1 for byte in xml if byte > 127)
    if no_ascii:
        return False, '%d bytes no ASCII (Nubefact respondería 2335)' % no_ascii
    return True, 'ASCII con cabecera ISO-8859-1'


def revisar_xsd(root):
    tipo = etree.QName(root).localname
    if tipo in SIN_XSD:
        # None = no aplica: no es un error, pero tampoco se puede afirmar que sea válido.
        return None, 'sin XSD local para %s (esquema propio de SUNAT): lo valida el OSE' % tipo
    if tipo not in ESQUEMAS:
        return False, 'tipo de documento desconocido: %s' % tipo
    esquema = etree.XMLSchema(etree.parse(str(XSD / ESQUEMAS[tipo]), parser()))
    if esquema.validate(root):
        return True, 'válido contra %s' % ESQUEMAS[tipo]
    errores = '; '.join('línea %d: %s' % (e.line, e.message) for e in list(esquema.error_log)[:3])
    return False, errores


def revisar_firma(xml):
    root = etree.fromstring(xml, parser())
    firma = root.find('.//ds:Signature', NS)
    if firma is None:
        return False, 'no tiene ds:Signature', None
    signed_info = etree.tostring(firma.find('ds:SignedInfo', NS), method='c14n')
    certificado = x509.load_der_x509_certificate(base64.b64decode(firma.findtext('.//ds:X509Certificate', namespaces=NS)))
    try:
        certificado.public_key().verify(base64.b64decode(firma.findtext('ds:SignatureValue', namespaces=NS)),
                                        signed_info, padding.PKCS1v15(), hashes.SHA256())
    except Exception:  # noqa: BLE001 - InvalidSignature u otro error criptográfico
        return False, 'SignatureValue no corresponde al certificado', None
    digest = firma.findtext('.//ds:DigestValue', namespaces=NS)
    firma.getparent().remove(firma)
    calculado = base64.b64encode(hashlib.sha256(etree.tostring(root, method='c14n')).digest()).decode()
    if calculado != digest:
        return False, 'DigestValue no coincide: el XML se modificó después de firmar', digest
    titular = certificado.subject.rfc4514_string()
    return True, 'SignatureValue y DigestValue correctos (certificado: %s)' % titular, digest


def resumen(root):
    def texto(ruta):
        return root.findtext(ruta, namespaces=NS) or '-'
    tipo = root.find('cbc:InvoiceTypeCode', NS)
    operacion = tipo.get('listID') if tipo is not None else '-'
    total = root.find('cac:LegalMonetaryTotal/cbc:PayableAmount', NS)
    if total is None:
        total = root.find('cac:RequestedMonetaryTotal/cbc:PayableAmount', NS)
    forma = [t.findtext('cbc:PaymentMeansID', namespaces=NS) for t in root.findall('cac:PaymentTerms', NS)
             if t.findtext('cbc:ID', namespaces=NS) == 'FormaPago']
    detraccion = [t for t in root.findall('cac:PaymentTerms', NS) if t.findtext('cbc:ID', namespaces=NS) == 'Detraccion']
    lineas = [
        ('Comprobante', '%s (tipo %s)' % (texto('cbc:ID'), tipo.text if tipo is not None else
                                          etree.QName(root).localname)),
        ('Emisor -> cliente', '%s -> %s' % (
            texto('cac:AccountingSupplierParty/cac:Party/cac:PartyIdentification/cbc:ID'),
            texto('cac:AccountingCustomerParty/cac:Party/cac:PartyIdentification/cbc:ID'))),
        ('Emisión', '%s %s' % (texto('cbc:IssueDate'), texto('cbc:IssueTime'))),
        ('Tipo de operación', operacion),
        ('Total', '%s %s' % (total.get('currencyID'), total.text) if total is not None else '-'),
        ('Forma de pago', ', '.join(forma) or '-'),
    ]
    if detraccion:
        d = detraccion[0]
        lineas.append(('Detracción', 'código %s, %s %%, S/ %s' % (
            d.findtext('cbc:PaymentMeansID', namespaces=NS), d.findtext('cbc:PaymentPercent', namespaces=NS),
            d.findtext('cbc:Amount', namespaces=NS))))
    return lineas


def main():
    origen = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != '-' else None
    xml = Path(origen).read_bytes() if origen else sys.stdin.buffer.read()
    if not xml.strip():
        sys.exit('Uso: validar_comprobante.py archivo.xml   (o el XML por la entrada estándar)')
    root = etree.fromstring(xml, parser())

    ok_cod, msg_cod = revisar_codificacion(xml)
    ok_xsd, msg_xsd = revisar_xsd(root)
    ok_firma, msg_firma, digest = revisar_firma(xml)

    for etiqueta, valor in resumen(root):
        print('%-18s %s' % (etiqueta + ':', valor))
    print('%-18s %s' % ('Hash (Digest):', digest or '-'))
    print()
    for etiqueta, ok, mensaje in (('Codificación', ok_cod, msg_cod), ('XSD UBL 2.1', ok_xsd, msg_xsd),
                                  ('Firma XMLDSig', ok_firma, msg_firma)):
        print('[%s] %-13s %s' % ({True: 'OK', False: 'FALLA', None: 'N/A'}[ok], etiqueta, mensaje))
    sys.exit(0 if ok_cod and ok_xsd is not False and ok_firma else 1)


if __name__ == '__main__':
    main()
