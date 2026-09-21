# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Sales Invoice → ZATCA link (PharmaClick directupdate pattern — opt-in only)."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import cint


def sales_invoice_zatca_on_submit(doc, method=None) -> None:
	"""Auto-run ZATCA when Branch has ZATCA enabled + auto-submit (default off)."""
	if doc.doctype != "Sales Invoice" or cint(doc.docstatus) != 1:
		return
	if getattr(doc.flags, "skip_zatca_auto_submit", False):
		return

	from omnexa_einvoice.branch_eta import resolve_branch_for_document
	from omnexa_einvoice.tax_engine.router import resolve_tax_provider_for_branch
	from omnexa_einvoice.zatca.branch_settings import branch_has_zatca

	branch = resolve_branch_for_document(doc)
	if not branch:
		return
	routing = resolve_tax_provider_for_branch(branch)
	if routing.get("country_code") != "SA":
		return
	if not branch_has_zatca(branch):
		return

	meta = frappe.get_meta("Branch")
	if not meta.has_field("zatca_auto_submit_on_si_submit"):
		return
	if not cint(frappe.db.get_value("Branch", branch, "zatca_auto_submit_on_si_submit")):
		return

	# Idempotent: skip if a successful/signed log already exists for this invoice
	if frappe.db.exists(
		"ZATCA Submission Log",
		{
			"reference_name": doc.name,
			"status": ["in", ["Signed", "Cleared", "Reported", "Submitted", "Queued"]],
		},
	):
		return

	phase_label = (frappe.db.get_value("Branch", branch, "zatca_phase") or "Phase 1").strip()
	phase = "phase2" if phase_label == "Phase 2" else "phase1"

	try:
		from omnexa_einvoice.tax_engine.countries.saudi import dispatch_zatca_for_sales_invoice

		dispatch_zatca_for_sales_invoice(doc, branch=branch, phase=phase)
	except Exception:
		frappe.log_error(title=_("ZATCA auto-submit failed for {0}").format(doc.name))
		# Never block Sales Invoice submit — PharmaClick manual fallback
