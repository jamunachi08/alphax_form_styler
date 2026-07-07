# AlphaX Form Styler — Neotec Integrated Solution
# Based on Form Styler by Raisul Islam (MIT License)
# DocType controller for AlphaX Style Rule with server-side CSS sanitization.

import frappe
from frappe.model.document import Document

from alphax_form_styler.utils import sanitize_color, sanitize_dimension

DIMENSION_FIELDS = (
    "field_width", "field_height",
    "column_width", "column_height",
)

COLOR_FIELDS = (
    "label_color", "field_text_color", "field_bg_color", "hover_bg_color",
)


class AlphaXStyleRule(Document):

    def validate(self):
        self._validate_criteria()
        self._sanitize_css_values()

    def _validate_criteria(self):
        """Ensure required fields are set based on apply_to."""
        if self.apply_to == "By Field Type" and not self.field_type:
            frappe.throw(frappe._("Please select a Field Type when 'Apply To' is 'By Field Type'."))

        if self.apply_to in ("Specific Field", "Multiple Fields in DocType", "All Fields in DocType"):
            if not self.doctype_name:
                frappe.throw(frappe._("Please select a DocType."))

        if self.apply_to == "Specific Field" and not self.fieldname:
            frappe.throw(frappe._("Please enter a Field Name for 'Specific Field'."))

        if self.apply_to == "Multiple Fields in DocType" and not self.fieldname:
            frappe.throw(frappe._("Please enter comma-separated Field Names."))

        # fieldnames feed CSS selectors client-side — keep them to safe charset
        if self.fieldname and self.fieldname not in ("__all__", "*"):
            for fn in str(self.fieldname).split(","):
                fn = fn.strip()
                if fn and not fn.replace("_", "").isalnum():
                    frappe.throw(
                        frappe._("Invalid field name: {0}").format(frappe.utils.escape_html(fn))
                    )

    def _sanitize_css_values(self):
        """Strictly validate every value that ends up in generated CSS.

        This is the injection barrier: rules are rendered into a global
        style block for every desk user, so no free-form CSS may pass.
        """
        for f in DIMENSION_FIELDS:
            self.set(f, sanitize_dimension(self.get(f)))
        for f in COLOR_FIELDS:
            self.set(f, sanitize_color(self.get(f)))

    def after_insert(self):
        self._clear_cache()

    def on_update(self):
        self._clear_cache()

    def on_trash(self):
        self._clear_cache()

    def _clear_cache(self):
        from alphax_form_styler.utils import clear_style_cache
        clear_style_cache()


def get_permission_query_conditions(user):
    """Only System Managers can list rules."""
    if "System Manager" in frappe.get_roles(user):
        return ""
    return "1=0"
