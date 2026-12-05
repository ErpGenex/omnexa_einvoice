# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Tax Officer dashboard data provider (TF-3/TF-5).

Whitelisted read-only API powering the `tax-officer-dashboard` page.
Sales and Purchase invoices ONLY (spec §3.4). Every figure is a real
query — no placeholders. Respects company/branch/date filters.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import getdate

INVOICE_DOCTYPES = ("Sales Invoice", "Purchase Invoice")


def _conds(table_alias, company, branch, from_date, to_date, date_field="posting_date"):
	conds, vals = [], []
	if company:
		conds.append(f"{table_alias}.company = %s")
		vals.append(company)
	if branch:
		conds.append(f"{table_alias}.branch = %s")
		vals.append(branch)
	if from_date:
		conds.append(f"{table_alias}.{date_field} >= %s")
		vals.append(getdate(from_date))
	if to_date:
		conds.append(f"{table_alias}.{date_field} <= %s")
		vals.append(getdate(to_date))
	return conds, vals


def _missing_submission_count(doctype, company, branch, from_date, to_date):
	conds, vals = _conds("i", company, branch, from_date, to_date)
	base = " AND ".join(conds) if conds else "1=1"
	return frappe.db.sql(
		f"""
		SELECT COUNT(*) AS c, COALESCE(SUM(i.grand_total),0) AS total
		FROM `tab{doctype}` i
		WHERE i.docstatus = 1 AND {base}
		  AND NOT EXISTS (
			SELECT 1 FROM `tabE Invoice Submission` s
			WHERE s.reference_doctype = %s AND s.reference_name = i.name AND s.operation = 'submit'
		  )
		""",
		[doctype] + vals,
		as_dict=True,
	)[0]


def _submission_counts(company, branch, from_date, to_date):
	conds, vals = _conds("s", company, branch, from_date, to_date, date_field="creation")
	base = " AND ".join(conds) if conds else "1=1"
	rows = frappe.db.sql(
		f"""
		SELECT s.status, s.submission_kind, COUNT(*) AS c
		FROM `tabE Invoice Submission` s
		WHERE s.operation = 'submit' AND {base}
		GROUP BY s.status, s.submission_kind
		""",
		vals,
		as_dict=True,
	)
	out = {"by_status": {}, "e_invoices": 0, "e_receipts": 0}
	for r in rows:
		out["by_status"][r.status] = out["by_status"].get(r.status, 0) + r.c
		if r.submission_kind == "E-Invoice":
			out["e_invoices"] += r.c
		else:
			out["e_receipts"] += r.c
	return out


def _recent_submissions(company, branch, limit=20):
	conds, vals = _conds("s", company, branch, None, None)
	base = " AND ".join(conds) if conds else "1=1"
	return frappe.db.sql(
		f"""
		SELECT s.name, s.reference_doctype, s.reference_name, s.submission_kind,
		       s.status, s.adapter_name, s.integration_message, s.creation
		FROM `tabE Invoice Submission` s
		WHERE s.operation = 'submit' AND {base}
		ORDER BY s.creation DESC LIMIT %s
		""",
		vals + [limit],
		as_dict=True,
	)


def _missing_invoices(doctype, company, branch, from_date, to_date, limit=20):
	conds, vals = _conds("i", company, branch, from_date, to_date)
	base = " AND ".join(conds) if conds else "1=1"
	return frappe.db.sql(
		f"""
		SELECT i.name, i.company, i.branch, i.posting_date, i.grand_total, i.currency
		FROM `tab{doctype}` i
		WHERE i.docstatus = 1 AND {base}
		  AND NOT EXISTS (
			SELECT 1 FROM `tabE Invoice Submission` s
			WHERE s.reference_doctype = %s AND s.reference_name = i.name AND s.operation = 'submit'
		  )
		ORDER BY i.posting_date DESC LIMIT %s
		""",
		vals + [doctype, limit],
		as_dict=True,
	)


def _failed_submissions(company, branch, limit=20):
	conds, vals = _conds("s", company, branch, None, None)
	base = " AND ".join(conds) if conds else "1=1"
	return frappe.db.sql(
		f"""
		SELECT s.name, s.reference_doctype, s.reference_name, s.status,
		       s.adapter_name, s.eta_error_code, s.integration_message, s.creation
		FROM `tabE Invoice Submission` s
		WHERE s.operation = 'submit' AND s.status = 'Failed' AND {base}
		ORDER BY s.creation DESC LIMIT %s
		""",
		vals + [limit],
		as_dict=True,
	)


def _e_invoice_value(company, branch, from_date, to_date):
	"""Total grand_total of submitted SI/PI that HAVE a submission record."""
	conds, vals = _conds("i", company, branch, from_date, to_date)
	base = " AND ".join(conds) if conds else "1=1"
	total = {"Sales Invoice": 0.0, "Purchase Invoice": 0.0}
	for dt in INVOICE_DOCTYPES:
		row = frappe.db.sql(
			f"""
			SELECT COALESCE(SUM(i.grand_total),0) AS t
			FROM `tab{dt}` i
			WHERE i.docstatus = 1 AND {base}
			  AND EXISTS (
				SELECT 1 FROM `tabE Invoice Submission` s
				WHERE s.reference_doctype = %s AND s.reference_name = i.name AND s.operation = 'submit'
			  )
			""",
			vals + [dt],
			as_dict=True,
		)[0]
		total[dt] = row.t
	return total


@frappe.whitelist()
def get_dashboard_data(company=None, branch=None, from_date=None, to_date=None):
	"""Unified payload for the Tax Officer dashboard page (spec §3.2)."""
	filters = {"company": company, "branch": branch, "from_date": from_date, "to_date": to_date}

	si_missing = _missing_submission_count("Sales Invoice", company, branch, from_date, to_date)
	pi_missing = _missing_submission_count("Purchase Invoice", company, branch, from_date, to_date)
	counts = _submission_counts(company, branch, from_date, to_date)
	by_status = counts["by_status"]

	si_receipts_missing = 0
	si_receipts_failed = by_status.get("Failed", 0)

	kpis = [
		{"key": "si_missing", "label": _("Sales Invoices Not E-Invoiced"), "label_ar": "فواتير مبيعات غير مرسلة إلكترونياً",
		 "value": si_missing.c, "value_ar": _("{0} ({1})").format(frappe.utils.fmt_money(si_missing.total), si_missing.c)},
		{"key": "pi_missing", "label": _("Purchase Invoices Not E-Invoiced"), "label_ar": "فواتير مشتريات غير مرسلة إلكترونياً",
		 "value": pi_missing.c, "value_ar": _("{0} ({1})").format(frappe.utils.fmt_money(pi_missing.total), pi_missing.c)},
		{"key": "sub_draft", "label": _("Submissions Draft"), "label_ar": "إرسالات مسودة", "value": by_status.get("Draft", 0)},
		{"key": "sub_queued", "label": _("Submissions Queued"), "label_ar": "إرسالات في الانتظار", "value": by_status.get("Queued", 0)},
		{"key": "sub_failed", "label": _("Submissions Failed"), "label_ar": "إرسالات فاشلة", "value": by_status.get("Failed", 0)},
		{"key": "sub_completed", "label": _("Submissions Completed"), "label_ar": "إرسالات مكتملة", "value": by_status.get("Completed", 0)},
		{"key": "receipts_draft_failed", "label": _("Receipts Draft/Failed"), "label_ar": "إيصالات مسودة/فاشلة",
		 "value": by_status.get("Draft", 0) + si_receipts_failed},
		{"key": "einvoice_value", "label": _("E-Invoice Value (Sales)"), "label_ar": "قيمة الفواتير الإلكترونية (مبيعات)",
		 "value": _e_invoice_value(company, branch, from_date, to_date)["Sales Invoice"]},
		{"key": "einvoice_value_pi", "label": _("E-Invoice Value (Purchases)"), "label_ar": "قيمة الفواتير الإلكترونية (مشتريات)",
		 "value": _e_invoice_value(company, branch, from_date, to_date)["Purchase Invoice"]},
	]

	return {
		"filters": filters,
		"kpis": kpis,
		"recent_submissions": _recent_submissions(company, branch),
		"missing_sales": _missing_invoices("Sales Invoice", company, branch, from_date, to_date),
		"missing_purchases": _missing_invoices("Purchase Invoice", company, branch, from_date, to_date),
		"failed_submissions": _failed_submissions(company, branch),
	}
