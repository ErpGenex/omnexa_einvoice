// Copyright (c) 2026, Omnexa and contributors
// License: MIT

frappe.pages["zatca-console"].on_page_load = function (wrapper) {
	const _scopeCo = () => (window.omnexa_core && omnexa_core.view_scope ? omnexa_core.view_scope.get().company : "") || frappe.defaults.get_default("company");
	frappe.ui.make_app_page({
		parent: wrapper,
		title: __("ZATCA Console"),
		single_column: true,
	});

	const $main = $(wrapper).find(".layout-main-section");
	$main.html(`
		<div class="zatca-console padding">
			<p class="text-muted">${__("Saudi ZATCA e-invoicing — links Sales Invoice lines to UBL (PharmaClick pattern), Phase 1 local + Phase 2 API.")}</p>
			<div class="form-group">
				<label>${__("Sales Invoice")}</label>
				<div class="zatca-si-link"></div>
			</div>
			<div class="form-group">
				<label>${__("Reference")}</label>
				<input type="text" class="form-control" id="zatca-ref" placeholder="SI-0001" />
			</div>
			<div class="form-group">
				<label>${__("Company")}</label>
				<input type="text" class="form-control" id="zatca-company" />
			</div>
			<div class="form-group">
				<label>${__("Document type")}</label>
				<select class="form-control" id="zatca-doctype">
					<option value="">${__("Auto from invoice")}</option>
					<option value="tax_invoice">tax_invoice</option>
					<option value="simplified_invoice">simplified_invoice</option>
					<option value="credit_note">credit_note</option>
				</select>
			</div>
			<button class="btn btn-primary" id="zatca-run-phase1">${__("Run Phase 1")}</button>
			<button class="btn btn-default" id="zatca-run-phase2">${__("Run Phase 2 (queue)")}</button>
			<pre class="small text-muted margin-top" id="zatca-output"></pre>
		</div>
	`);

	const si_control = frappe.ui.form.make_control({
		parent: $main.find(".zatca-si-link"),
		df: {
			fieldtype: "Link",
			options: "Sales Invoice",
			fieldname: "sales_invoice",
			placeholder: __("Select Sales Invoice"),
			change() {
				const v = si_control.get_value();
				if (v) {
					$("#zatca-ref").val(v);
					frappe.db.get_value("Sales Invoice", v, ["company", "branch"], (r) => {
						if (r && r.company) $("#zatca-company").val(r.company);
					});
				}
			},
		},
		render_input: true,
	});

	function runZatca(phase) {
		const docType = $("#zatca-doctype").val() || undefined;
		frappe.call({
			method: "omnexa_einvoice.zatca.submission.process_zatca_invoice",
			args: {
				reference_name: $("#zatca-ref").val(),
				document_type: docType || "tax_invoice",
				phase,
				company: $("#zatca-company").val() || _scopeCo(),
			},
			callback(r) {
				const data = r.message || r;
				if (phase === "phase1" && data.qr_image_base64) {
					$("#zatca-output").html(
						`<div class="text-center margin-bottom"><img src="data:image/png;base64,${data.qr_image_base64}" style="max-width:240px;" /><p class="small text-muted">${__(
							"ZATCA QR"
						)}</p></div><pre class="small">${frappe.utils.escape_html(
							JSON.stringify(data, null, 2)
						)}</pre>`
					);
				} else {
					$("#zatca-output").text(JSON.stringify(data, null, 2));
				}
			},
		});
	}

	if (!_scopeCo() || true) { const sc=_scopeCo(); if (sc && !$("#zatca-company").val()) $("#zatca-company").val(sc); }
	$("#zatca-run-phase1").on("click", () => runZatca("phase1"));
	$("#zatca-run-phase2").on("click", () => runZatca("phase2"));
};
