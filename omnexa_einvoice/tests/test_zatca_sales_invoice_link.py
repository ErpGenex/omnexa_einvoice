# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

import unittest
from types import SimpleNamespace

from omnexa_einvoice.zatca.phase1.ubl_builder import build_ubl_invoice_xml
from omnexa_einvoice.zatca.sales_invoice_mapper import (
	build_document_from_sales_invoice,
	resolve_zatca_document_type,
)


class TestZatcaSalesInvoiceMapper(unittest.TestCase):
	def _si(self, **kwargs):
		defaults = dict(
			name="SI-ZATCA-1",
			company="Co SA",
			customer="Cust-1",
			customer_name="Buyer Co",
			posting_date="2026-09-21",
			posting_time="10:00:00",
			currency="SAR",
			net_total=100,
			total_taxes_and_charges=15,
			grand_total=115,
			is_return=0,
			branch="SA-BR",
			items=[
				SimpleNamespace(
					item_code="ITEM-1",
					item_name="Pen",
					description="قلم",
					qty=2,
					rate=50,
					amount=100,
					net_amount=100,
					uom="Nos",
				)
			],
		)
		defaults.update(kwargs)
		return SimpleNamespace(**defaults)

	def test_maps_lines_and_totals(self):
		doc = build_document_from_sales_invoice(self._si())
		self.assertEqual(doc["reference_name"], "SI-ZATCA-1")
		self.assertEqual(len(doc["lines"]), 1)
		self.assertEqual(doc["lines"][0]["net_amount"], 100)
		self.assertAlmostEqual(doc["lines"][0]["tax_amount"], 15)
		self.assertEqual(doc["totals"]["grand_total"], 115)
		self.assertEqual(doc["buyer"]["name"], "Buyer Co")

	def test_return_is_credit_note(self):
		self.assertEqual(resolve_zatca_document_type(self._si(is_return=1)), "credit_note")

	def test_ubl_contains_pharmaclick_core_nodes(self):
		doc = build_document_from_sales_invoice(self._si())
		seller = {
			"name": "Seller EN",
			"name_ar": "بائع",
			"vat_registration": "300000000000003",
			"street": "Street 1",
			"building_number": "1234",
			"city": "Riyadh",
			"district": "District",
			"postal_code": "12345",
			"country": "SA",
			"registration_number": "1010000000",
		}
		xml, uid = build_ubl_invoice_xml(
			doc, icv=1, previous_hash="abc", seller=seller, buyer=doc["buyer"]
		)
		self.assertTrue(uid)
		for token in (
			"AdditionalDocumentReference",
			">ICV<",
			">PIH<",
			">QR<",
			"PostalAddress",
			"BuildingNumber",
			"TaxSubtotal",
			"ClassifiedTaxCategory",
			"ActualDeliveryDate",
			"PaymentMeansCode",
			"PartyIdentification",
		):
			self.assertIn(token, xml)


if __name__ == "__main__":
	unittest.main()
