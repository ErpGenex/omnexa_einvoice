frappe.pages["einvoice-tax-officer"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Tax Officer Dashboard"),
		single_column: true,
	});

	const $body = $(`
		<div class="einvoice-tax-officer">
			<div class="row mb-3">
				<div class="col-md-3" data-field="company"></div>
				<div class="col-md-2" data-field="branch"></div>
				<div class="col-md-2" data-field="from_date"></div>
				<div class="col-md-2" data-field="to_date"></div>
				<div class="col-md-3 d-flex align-items-end">
					<button class="btn btn-primary w-100" data-action="refresh">${__("Refresh")}</button>
				</div>
			</div>
			<div data-field="kpis" class="row mb-3"></div>
			<div class="row">
				<div class="col-md-6"><div data-field="recent"></div></div>
				<div class="col-md-6"><div data-field="missing"></div></div>
			</div>
			<div class="mt-3" data-field="failed"></div>
		</div>
	`);
	$(page.body).append($body);

	function mkControl(field, df) {
		return frappe.ui.form.make_control({
			parent: $body.find(`[data-field="${field}"]`),
			df: Object.assign({ fieldname: field }, df),
			render_input: true,
		});
	}

	const company = mkControl("company", {
		label: __("Company"), fieldtype: "Link", options: "Company",
		default: frappe.defaults.get_user_default("Company") || "",
	});
	const branch = mkControl("branch", { label: __("Branch"), fieldtype: "Link", options: "Branch" });
	{ const _sc = window.omnexa_core && omnexa_core.view_scope ? omnexa_core.view_scope.get() : {}; if (_sc.company) { company.set_value(_sc.company); company.df.read_only = 1; company.refresh(); } if (_sc.branch) { branch.set_value(_sc.branch); branch.df.read_only = 1; branch.refresh(); } }
	const fromDate = mkControl("from_date", { label: __("From Date"), fieldtype: "Date" });
	const toDate = mkControl("to_date", { label: __("To Date"), fieldtype: "Date" });

	function slug(dt) {
		return String(dt || "").toLowerCase().replace(/ /g, "-");
	}

	function table(title, rows, columns, emptyMsg) {
		if (!rows || !rows.length) {
			return `<div class="card mb-3"><div class="card-body"><h6>${title}</h6><p class="text-muted small">${emptyMsg}</p></div></div>`;
		}
		const head = columns.map((c) => `<th>${c.label}</th>`).join("");
		const body = rows
			.map(
				(r) =>
					"<tr>" +
					columns
						.map((c) => {
							let v = r[c.field];
							const route = c.route || (c.route_dt && r[c.route_dt] ? slug(r[c.route_dt]) : null);
							if (route && v) v = `<a href="/app/${route}/${encodeURIComponent(v)}">${frappe.utils.escape_html(String(v))}</a>`;
							else v = frappe.utils.escape_html(String(v ?? ""));
							return `<td>${v}</td>`;
						})
						.join("") +
					"</tr>"
			)
			.join("");
		return `<div class="card mb-3"><div class="card-body" style="overflow:auto"><h6>${title}</h6>
			<table class="table table-sm table-bordered"><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div></div>`;
	}

	function render(d) {
		const $k = $body.find('[data-field="kpis"]').empty();
		(d.kpis || []).forEach((k) => {
			const val = typeof k.value === "number" && k.key.includes("value") ? frappe.utils.fmt_money(k.value) : k.value;
			$k.append(`<div class="col-md-4 col-6 mb-2"><div class="card"><div class="card-body py-2">
				<div class="small text-muted">${frappe.utils.escape_html(k.label_ar || k.label)}</div>
				<div class="h5 mb-0">${frappe.utils.escape_html(String(val))}</div>
				${k.value_ar ? `<div class="small text-muted">${frappe.utils.escape_html(k.value_ar)}</div>` : ""}
			</div></div></div>`);
		});

		const subCols = [
			{ label: __("Reference"), field: "reference_name", route_dt: "reference_doctype" },
			{ label: __("Type"), field: "submission_kind" },
			{ label: __("Status"), field: "status" },
			{ label: __("Adapter"), field: "adapter_name" },
			{ label: __("Message"), field: "integration_message" },
		];
		$body.find('[data-field="recent"]').html(
			table(__("Recent Submissions"), d.recent_submissions, subCols, __("No submissions yet."))
		);

		const invCols = (route) => [
			{ label: __("Invoice"), field: "name", route: route },
			{ label: __("Company"), field: "company" },
			{ label: __("Date"), field: "posting_date" },
			{ label: __("Total"), field: "grand_total" },
		];
		$body.find('[data-field="missing"]').html(
			table(__("Sales — Missing Submission"), d.missing_sales, invCols("sales-invoice"), __("All covered.")) +
				table(__("Purchases — Missing Submission"), d.missing_purchases, invCols("purchase-invoice"), __("All covered."))
		);

		const failCols = [
			{ label: __("Submission"), field: "name", route: "e-invoice-submission" },
			{ label: __("Reference"), field: "reference_name" },
			{ label: __("Error"), field: "eta_error_code" },
			{ label: __("Message"), field: "integration_message" },
		];
		$body.find('[data-field="failed"]').html(
			table(__("Failed Submissions"), d.failed_submissions, failCols, __("No failures."))
		);
	}

	function refresh() {
		frappe.call({
			method: "omnexa_einvoice.tax_officer_dashboard.get_dashboard_data",
			args: {
				company: company.get_value(),
				branch: branch.get_value(),
				from_date: fromDate.get_value(),
				to_date: toDate.get_value(),
			},
			freeze: true,
			freeze_message: __("Loading…"),
			callback: (r) => render(r.message || {}),
		});
	}

	$body.find('[data-action="refresh"]').on("click", refresh);
	refresh();
};
