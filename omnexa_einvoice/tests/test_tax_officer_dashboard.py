# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""TF-5 — Tax Officer dashboard acceptance tests."""

import frappe
from frappe.tests.utils import FrappeTestCase

from omnexa_einvoice.tax_officer_dashboard import get_dashboard_data
from omnexa_einvoice.omnexa_einvoice.report.e_invoice_coverage import e_invoice_coverage as coverage_report


class TestTaxOfficerDashboard(FrappeTestCase):
	def test_dashboard_data_shape(self):
		d = get_dashboard_data()
		self.assertIn("kpis", d)
		self.assertIn("recent_submissions", d)
		self.assertIn("missing_sales", d)
		self.assertIn("missing_purchases", d)
		self.assertIn("failed_submissions", d)
		keys = {k["key"] for k in d["kpis"]}
		self.assertTrue(
			{"si_missing", "pi_missing", "sub_failed", "sub_completed"} <= keys
		)

	def test_coverage_report_si_only_filter(self):
		cols, data = coverage_report.execute({"doc_type": "Sales Invoice"})
		self.assertTrue(all(r["doc_type"] == "Sales Invoice" for r in data))
		self.assertEqual(len(cols), 11)

	def test_coverage_report_pi_only_filter(self):
		cols, data = coverage_report.execute({"doc_type": "Purchase Invoice"})
		self.assertTrue(all(r["doc_type"] == "Purchase Invoice" for r in data))

	def test_missing_flag_consistency(self):
		# An invoice counted as covered in the dashboard must show has_submission in the report.
		d = get_dashboard_data()
		cols, data = coverage_report.execute({})
		covered = {r["invoice"] for r in data if r["has_submission"]}
		# every submission in DB must belong to a covered invoice row
		subs = frappe.get_all(
			"E Invoice Submission",
			filters={"operation": "submit"},
			fields=["reference_doctype", "reference_name"],
		)
		for s in subs:
			self.assertIn(s.reference_name, covered)

	def test_tax_officer_role_exists(self):
		self.assertTrue(frappe.db.exists("Role", "Tax Officer"))

	def test_page_and_workspace_exist(self):
		self.assertTrue(frappe.db.exists("Page", "einvoice-tax-officer"))
		self.assertTrue(frappe.db.exists("Workspace", "Tax Officer Dashboard"))
		self.assertTrue(frappe.db.exists("Report", "E-Invoice Coverage"))

	def test_tax_officer_readonly_docperms(self):
		for dt in ("E Invoice Submission", "Country Tax Submission Log", "ZATCA Submission Log"):
			perms = frappe.get_all(
				"Custom DocPerm",
				filters={"parent": dt, "role": "Tax Officer"},
				fields=["read", "write", "create", "submit", "cancel"],
			)
			self.assertTrue(perms, f"missing Custom DocPerm for {dt}")
			p = perms[0]
			self.assertEqual(p.read, 1)
			self.assertEqual(p.write, 0)
			self.assertEqual(p.create, 0)
			self.assertEqual(p.submit, 0)
			self.assertEqual(p.cancel, 0)
