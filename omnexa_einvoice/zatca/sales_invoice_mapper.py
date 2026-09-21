# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Map Sales Invoice → ZATCA document payload (PharmaClick soldinv → UBL pattern)."""

from __future__ import annotations

import uuid
from typing import Any

import frappe
from frappe.utils import cint, flt, getdate

from omnexa_einvoice.zatca.constants import (
	COUNTRY_CODE_SA,
	DOCUMENT_CREDIT_NOTE,
	DOCUMENT_SIMPLIFIED_INVOICE,
	DOCUMENT_TAX_INVOICE,
)


def _customer_vat(customer: str | None) -> str:
	if not customer:
		return ""
	try:
		meta = frappe.get_meta("Customer")
	except Exception:
		return ""
	for field in ("tax_id", "vat_number", "custom_vat_number"):
		if meta.has_field(field):
			val = (frappe.db.get_value("Customer", customer, field) or "").strip()
			if val:
				return val
	return ""


def _customer_type(customer: str | None) -> str:
	if not customer:
		return "Company"
	try:
		return (frappe.db.get_value("Customer", customer, "customer_type") or "Company").strip()
	except Exception:
		return "Company"


def resolve_zatca_document_type(si) -> str:
	"""B2C Individual → simplified; return → credit_note; else standard tax invoice."""
	if cint(getattr(si, "is_return", 0)):
		return DOCUMENT_CREDIT_NOTE
	ctype = _customer_type(getattr(si, "customer", None))
	if ctype == "Individual":
		return DOCUMENT_SIMPLIFIED_INVOICE
	# No buyer VAT → often simplified B2C (PharmaClick retail default)
	if not _customer_vat(getattr(si, "customer", None)):
		# Prefer standard when CSR profile is standard-only; caller may override.
		return DOCUMENT_SIMPLIFIED_INVOICE
	return DOCUMENT_TAX_INVOICE


def build_document_from_sales_invoice(si, *, document_type: str | None = None) -> dict[str, Any]:
	"""Canonical ZATCA document from a submitted/draft Sales Invoice (read-only)."""
	doc_type = (document_type or resolve_zatca_document_type(si)).strip().lower()
	posting_date = str(getdate(si.posting_date) or getdate())
	posting_time = str(getattr(si, "posting_time", None) or "00:00:00")
	if " " in posting_time:
		posting_time = posting_time.split(" ")[-1]
	issue_datetime = f"{posting_date}T{posting_time}"

	lines: list[dict[str, Any]] = []
	for row in si.items or []:
		qty = flt(row.qty) or 1.0
		rate = flt(row.rate)
		net_raw = getattr(row, "net_amount", None)
		if net_raw is not None:
			net = flt(net_raw)
		else:
			net = flt(getattr(row, "amount", None)) or qty * rate
		# Distribute invoice tax across lines when line tax is absent
		tax_amt = flt(getattr(row, "tax_amount", None) or 0)
		tax_rate = 15.0
		if tax_amt <= 0 and flt(si.total_taxes_and_charges) and flt(si.net_total):
			tax_amt = flt(si.total_taxes_and_charges) * (net / flt(si.net_total))
			tax_rate = round((tax_amt / net) * 100, 2) if net else 15.0
		elif tax_amt > 0 and net:
			tax_rate = round((tax_amt / net) * 100, 2)
		lines.append(
			{
				"item_code": getattr(row, "item_code", None),
				"description": (
					getattr(row, "description", None)
					or getattr(row, "item_name", None)
					or getattr(row, "item_code", None)
					or "Item"
				).strip(),
				"qty": qty,
				"quantity": qty,
				"unit_price": rate,
				"rate": rate,
				"net_amount": net,
				"tax_rate": tax_rate,
				"tax_amount": tax_amt,
				"unit_code": "PCE",
			}
		)

	if not lines:
		lines = [
			{
				"description": "Item",
				"qty": 1,
				"quantity": 1,
				"unit_price": flt(si.net_total) or 0,
				"rate": flt(si.net_total) or 0,
				"net_amount": flt(si.net_total) or 0,
				"tax_rate": 15,
				"tax_amount": flt(si.total_taxes_and_charges) or 0,
				"unit_code": "PCE",
			}
		]

	buyer_vat = _customer_vat(si.customer)
	buyer = {
		"name": si.customer_name or si.customer or "Customer",
		"vat_registration": buyer_vat,
		"customer": si.customer,
		"customer_type": _customer_type(si.customer),
	}

	return {
		"uuid": str(uuid.uuid4()),
		"document_type": doc_type,
		"reference_doctype": "Sales Invoice",
		"reference_name": si.name,
		"issue_datetime": issue_datetime,
		"currency": si.currency or "SAR",
		"country": COUNTRY_CODE_SA,
		"company": si.company,
		"branch": (getattr(si, "branch", None) or "").strip() or None,
		"customer": si.customer,
		"buyer": buyer,
		"delivery_date": posting_date,
		"payment_means_code": "10",
		"lines": lines,
		"totals": {
			"net_total": flt(si.net_total),
			"tax_total": flt(si.total_taxes_and_charges),
			"grand_total": flt(si.grand_total),
			"discount_total": flt(getattr(si, "discount_amount", 0) or 0),
		},
	}


def attach_sales_invoice_document(payload: dict[str, Any]) -> dict[str, Any]:
	"""If payload references a Sales Invoice and has no lines, load real invoice data."""
	doc = payload.get("document")
	if isinstance(doc, dict) and doc.get("lines"):
		return payload
	ref = (payload.get("reference_name") or "").strip()
	if not ref or not frappe.db.exists("Sales Invoice", ref):
		return payload
	si = frappe.get_doc("Sales Invoice", ref)
	mapped = build_document_from_sales_invoice(
		si, document_type=payload.get("document_type")
	)
	# Keep explicit document_type from caller when provided
	if payload.get("document_type"):
		mapped["document_type"] = payload["document_type"]
	out = dict(payload)
	out["document"] = mapped
	out.setdefault("company", si.company)
	if not out.get("branch"):
		out["branch"] = mapped.get("branch")
	out.setdefault("document_type", mapped["document_type"])
	return out
