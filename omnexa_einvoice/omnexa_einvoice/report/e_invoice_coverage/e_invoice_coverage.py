# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""E-Invoice Coverage — SI/PI submitted invoices vs their submission records (TF-3).

Sales and Purchase invoices ONLY (spec §3.4). Every number comes from a
real query; rows link back to the source invoice and submission.
"""

import frappe
from frappe import _
from frappe.utils import cint, getdate

INVOICE_DOCTYPES = ("Sales Invoice", "Purchase Invoice")


def _filters(filters):
	company = filters.get("company")
	doc_type = filters.get("doc_type")
	from_date = filters.get("from_date")
	to_date = filters.get("to_date")
	status = filters.get("status")
	return company, doc_type, from_date, to_date, status


def _invoice_rows(filters, doctype):
	company, doc_type, from_date, to_date, status = _filters(filters)
	conds = ["docstatus = 1"]
	vals = []
	if company:
		conds.append("company = %s")
		vals.append(company)
	if from_date:
		conds.append("posting_date >= %s")
		vals.append(getdate(from_date))
	if to_date:
		conds.append("posting_date <= %s")
		vals.append(getdate(to_date))
	if doctype == "Sales Invoice" and status:
		conds.append("status = %s")
		vals.append(status)
	return frappe.db.sql(
		f"""
		SELECT name, company, branch, posting_date, grand_total, currency
		FROM `tab{doctype}`
		WHERE {' AND '.join(conds)}
		ORDER BY posting_date DESC, name DESC
		LIMIT 2000
		""",
		vals,
		as_dict=True,
	)


def _submission_map(doctype, names):
	"""Latest submit-operation submission per invoice name."""
	if not names:
		return {}
	rows = frappe.get_all(
		"E Invoice Submission",
		filters={
			"reference_doctype": doctype,
			"reference_name": ["in", names],
			"operation": "submit",
		},
		fields=["name", "reference_name", "status", "submission_kind", "adapter_name", "creation"],
		order_by="creation desc",
	)
	out = {}
	for r in rows:
		out.setdefault(r.reference_name, r)  # first = latest
	return out


def execute(filters=None):
	filters = filters or {}
	company, doc_type, from_date, to_date, status = _filters(filters)

	columns = [
		{"label": _("DocType"), "fieldname": "doc_type", "fieldtype": "Data", "width": 110},
		{"label": _("Invoice"), "fieldname": "invoice", "fieldtype": "Dynamic Link", "options": "doc_type", "width": 150},
		{"label": _("Company"), "fieldname": "company", "fieldtype": "Link", "options": "Company", "width": 120},
		{"label": _("Branch"), "fieldname": "branch", "fieldtype": "Link", "options": "Branch", "width": 110},
		{"label": _("Posting Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 100},
		{"label": _("Grand Total"), "fieldname": "grand_total", "fieldtype": "Currency", "width": 120},
		{"label": _("Currency"), "fieldname": "currency", "fieldtype": "Link", "options": "Currency", "width": 80},
		{"label": _("Has Submission"), "fieldname": "has_submission", "fieldtype": "Check", "width": 90},
		{"label": _("Submission"), "fieldname": "submission", "fieldtype": "Link", "options": "E Invoice Submission", "width": 140},
		{"label": _("Submission Status"), "fieldname": "submission_status", "fieldtype": "Data", "width": 110},
		{"label": _("Adapter"), "fieldname": "adapter", "fieldtype": "Data", "width": 110},
	]

	data = []
	doctypes = [d for d in INVOICE_DOCTYPES if not doc_type or d == doc_type]
	for dt in doctypes:
		invoices = _invoice_rows(filters, dt)
		smap = _submission_map(dt, [i.name for i in invoices])
		for inv in invoices:
			sub = smap.get(inv.name)
			data.append(
				{
					"doc_type": dt,
					"invoice": inv.name,
					"company": inv.company,
					"branch": inv.branch,
					"posting_date": inv.posting_date,
					"grand_total": inv.grand_total,
					"currency": inv.currency,
					"has_submission": 1 if sub else 0,
					"submission": sub.name if sub else None,
					"submission_status": sub.status if sub else _("Missing"),
					"adapter": sub.adapter_name if sub else None,
				}
			)
	return columns, data
