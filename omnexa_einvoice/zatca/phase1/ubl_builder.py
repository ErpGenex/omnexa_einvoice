# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""ZATCA UBL 2.1 invoice builder — aligned with PharmaClick / saleh7 php-zatca-xml fields."""

from __future__ import annotations

import uuid
import xml.etree.ElementTree as ET
from typing import Any

from frappe.utils import flt, now_datetime

from omnexa_einvoice.zatca.constants import (
	DOCUMENT_CREDIT_NOTE,
	DOCUMENT_SIMPLIFIED_INVOICE,
	DOCUMENT_TAX_INVOICE,
)

NS = {
	"": "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2",
	"cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
	"cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
	"ext": "urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2",
}


def _sub(parent, tag: str, text: str | None = None, **attrs) -> ET.Element:
	prefix, local = tag.split(":") if ":" in tag else ("", tag)
	if prefix:
		qname = f"{{{NS[prefix]}}}{local}"
	else:
		qname = f"{{{NS['']}}}{local}"
	el = ET.SubElement(parent, qname, attrib={k: str(v) for k, v in attrs.items()})
	if text is not None:
		el.text = str(text)
	return el


def invoice_type_code(document_type: str, is_simplified: bool) -> tuple[str, str]:
	"""Return (type_code, name attribute) per ZATCA / InvoiceTypeCode.php."""
	if document_type == DOCUMENT_CREDIT_NOTE:
		return "381", "0200000" if is_simplified else "0100000"
	if document_type == DOCUMENT_SIMPLIFIED_INVOICE or is_simplified:
		return "388", "0200000"
	return "388", "0100000"


def _add_postal_address(party: ET.Element, addr: dict[str, Any] | None) -> None:
	if not addr:
		return
	street = (addr.get("street") or "").strip()
	building = (addr.get("building") or addr.get("building_number") or "").strip()
	city = (addr.get("city") or "").strip()
	district = (addr.get("district") or "").strip()
	postal = (addr.get("postal_code") or "").strip()
	country = (addr.get("country") or "SA").strip() or "SA"
	if not any((street, building, city, district, postal)):
		return
	postal_addr = _sub(party, "cac:PostalAddress")
	if street:
		_sub(postal_addr, "cbc:StreetName", street)
	if building:
		_sub(postal_addr, "cbc:BuildingNumber", building)
	if district:
		_sub(postal_addr, "cbc:CitySubdivisionName", district)
	if city:
		_sub(postal_addr, "cbc:CityName", city)
	if postal:
		_sub(postal_addr, "cbc:PostalZone", postal)
	country_el = _sub(postal_addr, "cac:Country")
	_sub(country_el, "cbc:IdentificationCode", country)


def build_ubl_invoice_xml(
	payload: dict[str, Any],
	*,
	icv: int,
	previous_hash: str,
	seller: dict[str, Any],
	buyer: dict[str, Any] | None = None,
) -> tuple[str, str]:
	"""Return (xml_string, uuid)."""
	inv_uuid = payload.get("uuid") or str(uuid.uuid4())
	document_type = payload.get("document_type") or DOCUMENT_TAX_INVOICE
	is_simplified = document_type == DOCUMENT_SIMPLIFIED_INVOICE
	type_code, type_name = invoice_type_code(document_type, is_simplified)
	issue_dt = payload.get("issue_datetime") or now_datetime().isoformat()
	currency = payload.get("currency") or "SAR"
	reference = payload.get("reference_name") or ""

	ET.register_namespace("", NS[""])
	ET.register_namespace("cac", NS["cac"])
	ET.register_namespace("cbc", NS["cbc"])
	ET.register_namespace("ext", NS["ext"])

	root = ET.Element(f"{{{NS['']}}}Invoice")

	# UBLExtensions placeholder — populated after signing
	exts = _sub(root, "ext:UBLExtensions")
	ext = _sub(exts, "ext:UBLExtension")
	_sub(ext, "ext:ExtensionContent")

	_sub(root, "cbc:UBLVersionID", "2.1")
	_sub(root, "cbc:ProfileID", "reporting:1.0")
	_sub(root, "cbc:ID", reference)
	_sub(root, "cbc:UUID", inv_uuid)
	_sub(root, "cbc:IssueDate", issue_dt[:10])
	_sub(root, "cbc:IssueTime", issue_dt[11:19] if len(issue_dt) > 11 else "00:00:00")
	_sub(root, "cbc:InvoiceTypeCode", type_code, name=type_name)
	_sub(root, "cbc:DocumentCurrencyCode", currency)
	_sub(root, "cbc:TaxCurrencyCode", currency)

	# ICV / PIH / QR — PharmaClick AdditionalDocumentReference pattern
	icv_ref = _sub(root, "cac:AdditionalDocumentReference")
	_sub(icv_ref, "cbc:ID", "ICV")
	_sub(icv_ref, "cbc:UUID", str(icv))
	if previous_hash:
		pih_ref = _sub(root, "cac:AdditionalDocumentReference")
		_sub(pih_ref, "cbc:ID", "PIH")
		attach = _sub(pih_ref, "cac:Attachment")
		_sub(attach, "cbc:EmbeddedDocumentBinaryObject", previous_hash, mimeCode="text/plain")

	qr_ref = _sub(root, "cac:AdditionalDocumentReference")
	_sub(qr_ref, "cbc:ID", "QR")

	# Supplier (AccountingSupplierParty)
	supplier = _sub(root, "cac:AccountingSupplierParty")
	party = _sub(supplier, "cac:Party")
	crn = (seller.get("registration_number") or seller.get("crn") or "").strip()
	if crn:
		pid = _sub(party, "cac:PartyIdentification")
		_sub(pid, "cbc:ID", crn, schemeID="CRN")
	_sub(party, "cbc:RegistrationName", seller.get("name_ar") or seller.get("name") or "")
	_add_postal_address(party, seller)
	tax_scheme = _sub(party, "cac:PartyTaxScheme")
	_sub(tax_scheme, "cbc:CompanyID", seller.get("vat_registration") or "")
	ts = _sub(tax_scheme, "cac:TaxScheme")
	_sub(ts, "cbc:ID", "VAT")

	# Customer — required for standard tax invoices
	buyer = buyer or payload.get("buyer")
	if buyer and not is_simplified:
		customer = _sub(root, "cac:AccountingCustomerParty")
		cparty = _sub(customer, "cac:Party")
		_sub(cparty, "cbc:RegistrationName", buyer.get("name") or "Customer")
		_add_postal_address(cparty, buyer)
		if buyer.get("vat_registration"):
			ctax = _sub(cparty, "cac:PartyTaxScheme")
			_sub(ctax, "cbc:CompanyID", buyer.get("vat_registration"))
			cts = _sub(ctax, "cac:TaxScheme")
			_sub(cts, "cbc:ID", "VAT")

	# Delivery + PaymentMeans (saleh7 example)
	delivery_date = (payload.get("delivery_date") or issue_dt[:10])[:10]
	delivery = _sub(root, "cac:Delivery")
	_sub(delivery, "cbc:ActualDeliveryDate", delivery_date)

	payment = _sub(root, "cac:PaymentMeans")
	_sub(payment, "cbc:PaymentMeansCode", payload.get("payment_means_code") or "10")

	totals = payload.get("totals") or {}
	tax_total_amt = flt(totals.get("tax_total"))
	net_total = flt(totals.get("net_total"))
	grand_total = flt(totals.get("grand_total"))
	discount = flt(totals.get("discount_total"))

	# TaxTotal + TaxSubTotal (category S / 15%)
	tax_total = _sub(root, "cac:TaxTotal")
	_sub(tax_total, "cbc:TaxAmount", f"{tax_total_amt:.2f}", currencyID=currency)
	tax_sub = _sub(tax_total, "cac:TaxSubtotal")
	_sub(tax_sub, "cbc:TaxableAmount", f"{net_total:.2f}", currencyID=currency)
	_sub(tax_sub, "cbc:TaxAmount", f"{tax_total_amt:.2f}", currencyID=currency)
	tax_cat = _sub(tax_sub, "cac:TaxCategory")
	_sub(tax_cat, "cbc:ID", "S")
	pct = 15.0
	if net_total:
		pct = round((tax_total_amt / net_total) * 100, 2) if tax_total_amt else 15.0
	_sub(tax_cat, "cbc:Percent", f"{pct:.2f}")
	tax_scheme_el = _sub(tax_cat, "cac:TaxScheme")
	_sub(tax_scheme_el, "cbc:ID", "VAT")

	legal = _sub(root, "cac:LegalMonetaryTotal")
	_sub(legal, "cbc:LineExtensionAmount", f"{net_total:.2f}", currencyID=currency)
	_sub(legal, "cbc:TaxExclusiveAmount", f"{net_total:.2f}", currencyID=currency)
	_sub(legal, "cbc:TaxInclusiveAmount", f"{grand_total:.2f}", currencyID=currency)
	if discount:
		_sub(legal, "cbc:AllowanceTotalAmount", f"{discount:.2f}", currencyID=currency)
	_sub(legal, "cbc:PrepaidAmount", "0.00", currencyID=currency)
	_sub(legal, "cbc:PayableAmount", f"{grand_total:.2f}", currencyID=currency)

	for idx, line in enumerate(payload.get("lines") or [], start=1):
		iline = _sub(root, "cac:InvoiceLine")
		_sub(iline, "cbc:ID", str(idx))
		qty = flt(line.get("qty", line.get("quantity", 1)))
		unit = (line.get("unit_code") or "PCE").strip() or "PCE"
		_sub(iline, "cbc:InvoicedQuantity", f"{qty:.2f}", unitCode=unit)
		net_amt = flt(line.get("net_amount"))
		_sub(iline, "cbc:LineExtensionAmount", f"{net_amt:.2f}", currencyID=currency)

		line_tax = flt(line.get("tax_amount"))
		line_tax_total = _sub(iline, "cac:TaxTotal")
		_sub(line_tax_total, "cbc:TaxAmount", f"{line_tax:.2f}", currencyID=currency)
		_sub(
			line_tax_total,
			"cbc:RoundingAmount",
			f"{net_amt + line_tax:.2f}",
			currencyID=currency,
		)

		item = _sub(iline, "cac:Item")
		_sub(item, "cbc:Name", line.get("description") or "Item")
		line_pct = flt(line.get("tax_rate") or pct)
		classified = _sub(item, "cac:ClassifiedTaxCategory")
		_sub(classified, "cbc:ID", "S")
		_sub(classified, "cbc:Percent", f"{line_pct:.2f}")
		cts = _sub(classified, "cac:TaxScheme")
		_sub(cts, "cbc:ID", "VAT")

		price = _sub(iline, "cac:Price")
		_sub(
			price,
			"cbc:PriceAmount",
			f"{flt(line.get('unit_price', line.get('rate', 0))):.2f}",
			currencyID=currency,
		)
		_sub(price, "cbc:BaseQuantity", "1.00", unitCode=unit)

	xml_bytes = ET.tostring(root, encoding="utf-8", xml_declaration=True)
	return xml_bytes.decode("utf-8"), inv_uuid
