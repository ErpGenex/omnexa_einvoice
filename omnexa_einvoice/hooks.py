app_name = "omnexa_einvoice"
app_title = "ErpGenEx — E-Invoice"
app_publisher = "ErpGenEx"
app_description = "Egypt e-Invoice and e-Receipt integrations"
app_email = "dev@erpgenex.com"
app_license = "mit"

# Apps
# ------------------

required_apps = ["omnexa_core"]

# Register ETA / ZATCA adapters on the shared IntegrationHub (see ``omnexa_core``).
omnexa_register_integration_hub = [
	"omnexa_einvoice.register_hub.register_einvoice_adapters",
]

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "omnexa_einvoice",
# 		"logo": "/assets/omnexa_einvoice/logo.png",
# 		"title": "Omnexa Einvoice",
# 		"route": "/omnexa_einvoice",
# 		"has_permission": "omnexa_einvoice.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/omnexa_einvoice/css/omnexa_einvoice.css"
app_include_js = [
	"/assets/omnexa_einvoice/js/einvoice_usb_agent.js",
	"/assets/omnexa_einvoice/js/branch_tax_connection.js",
]

# include js, css files in header of web template
# web_include_css = "/assets/omnexa_einvoice/css/omnexa_einvoice.css"
# web_include_js = "/assets/omnexa_einvoice/js/omnexa_einvoice.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "omnexa_einvoice/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
doctype_js = {
	"E Invoice Submission": "public/js/e_invoice_submission.js",
	"Sales Invoice": [
		"public/js/sales_invoice_einvoice.js",
		"public/js/sales_invoice_einvoice_print.js",
		"public/js/sales_invoice_tax_country.js",
	],
	"POS Invoice": "public/js/pos_invoice_ereceipt.js",
	"Branch": [
		"public/js/branch_tax_connection.js",
		"public/js/branch_tax_country.js",
		"public/js/branch_country_tax_tab.js",
		"public/js/branch_country_tax_test.js",
		"public/js/zatca_qr_display.js",
		"public/js/branch_eta_settings.js",
	],
	"Country Tax Settings": "doctype/country_tax_settings/country_tax_settings.js"
	}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "omnexa_einvoice/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
jinja = {
	"methods": [
		"omnexa_einvoice.einvoice_print.jinja_methods.einvoice_print_context",
	]}

# Installation
# ------------

before_install = "omnexa_einvoice.install.enforce_supported_frappe_version"
before_migrate = "omnexa_einvoice.install.enforce_supported_frappe_version"

# Uninstallation
# ------------

# before_uninstall = "omnexa_einvoice.uninstall.before_uninstall"
# after_uninstall = "omnexa_einvoice.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "omnexa_einvoice.utils.before_app_install"
# after_app_install = "omnexa_einvoice.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "omnexa_einvoice.utils.before_app_uninstall"
# after_app_uninstall = "omnexa_einvoice.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "omnexa_einvoice.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# DocType Class
# ---------------
# Override standard doctype classes

# override_doctype_class = {
# 	"ToDo": "custom_app.overrides.CustomToDo"
# }

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
	"Branch": {
		"validate": [
			"omnexa_einvoice.tax_engine.branch_validate.validate_branch_tax_country",
			"omnexa_einvoice.branch_eta.validate_branch_eta_settings",
		]},
	"Sales Invoice": {
		"before_validate": "omnexa_einvoice.sales_invoice_eta.normalize_sales_invoice_eta_billing_type_field",
		"validate": "omnexa_einvoice.sales_invoice_eta.validate_sales_invoice_eta_billing_type",
		"before_submit": "omnexa_einvoice.e_invoice_hooks.sales_invoice_before_submit",
		"on_submit": [
			"omnexa_einvoice.e_invoice_hooks.sales_invoice_on_submit",
			"omnexa_einvoice.international_tax_hooks.sales_invoice_international_tax_on_submit",
			"omnexa_einvoice.zatca.hooks.sales_invoice_zatca_on_submit",
		]},
	"POS Invoice": {
		"on_submit": "omnexa_einvoice.e_invoice_hooks.pos_invoice_on_submit"},
	"Purchase Invoice": {
		"on_submit": "omnexa_einvoice.e_invoice_hooks.purchase_invoice_on_submit"}
	}

# Scheduled Tasks
# ---------------

scheduler_events = {
	"hourly_long": [
		"omnexa_einvoice.e_invoice.auto_submit.autosubmit_einvoice_batch_process",
	]}

# Testing
# -------

# before_tests = "omnexa_einvoice.install.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "omnexa_einvoice.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "omnexa_einvoice.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
before_request = ["omnexa_einvoice.license_gate.before_request"]
# after_request = ["omnexa_einvoice.utils.after_request"]

# Job Events
# ----------
# before_job = ["omnexa_einvoice.utils.before_job"]
# after_job = ["omnexa_einvoice.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{}",
# 		"filter_by": "{}",
# 		"redact_fields": ["{}", "{}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{}",
# 		"filter_by": "{}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"omnexa_einvoice.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []

