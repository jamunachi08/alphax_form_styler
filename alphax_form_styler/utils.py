# AlphaX Form Styler — Neotec Integrated Solution
# Based on Form Styler by Raisul Islam (MIT License)
# Security-hardened fork: role enforcement, CSS sanitization, no manual commits.

import json
import re

import frappe

CACHE_KEY = "alphax_form_styler_rules_cache"
META_CACHE_KEY = "alphax_form_styler_meta_bulk"

MANAGER_ROLE = "System Manager"

# Fields a Page-UI upsert is allowed to touch. Anything else is dropped.
ALLOWED_RULE_FIELDS = frozenset({
    "rule_name", "is_active", "priority",
    "apply_to", "target_element",
    "doctype_name", "fieldname", "field_type",
    "field_width", "field_height",
    "column_width", "column_height",
    "label_color", "field_text_color", "field_bg_color",
    "hover_effect", "hover_bg_color",
    "enable_resize",
})

RULE_FETCH_FIELDS = [
    "name", "rule_name", "is_active",
    "apply_to", "doctype_name", "fieldname", "field_type", "target_element",
    "field_width", "field_height",
    "column_width", "column_height",
    "label_color", "field_text_color", "field_bg_color",
    "hover_effect", "hover_bg_color",
    "priority",
]

LAYOUT_FIELDTYPES = frozenset({"Section Break", "Column Break", "Tab Break"})

# ---------------------------------------------------------------------------
# CSS sanitization
# ---------------------------------------------------------------------------

_HEX_COLOR = re.compile(r"^#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
_RGB_COLOR = re.compile(
    r"^rgba?\(\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}\s*(?:,\s*(?:0|1|0?\.\d+)\s*)?\)$"
)
_NAMED_COLOR = re.compile(r"^[a-zA-Z]{3,25}$")  # e.g. red, transparent, rebeccapurple
_DIMENSION = re.compile(r"^\d+(?:\.\d+)?(px|rem|em|%|vw|vh)$")
_DIMENSION_KEYWORDS = frozenset({"auto", "inherit", "unset", "initial"})


def sanitize_color(value):
    """Return a safe CSS color string or None. Raises on hostile input."""
    if not value:
        return None
    value = str(value).strip()
    if _HEX_COLOR.match(value) or _RGB_COLOR.match(value) or _NAMED_COLOR.match(value):
        return value
    frappe.throw(
        frappe._("Invalid color value: {0}. Use hex (#RRGGBB), rgb()/rgba() or a CSS color name.").format(
            frappe.utils.escape_html(value)
        )
    )


def sanitize_dimension(value):
    """Return a safe CSS size string or None. Bare numbers become px."""
    if not value:
        return None
    value = str(value).strip()
    if value in _DIMENSION_KEYWORDS:
        return value
    if _DIMENSION.match(value):
        return value
    try:
        float(value)
        return value + "px"
    except ValueError:
        frappe.throw(
            frappe._("Invalid CSS size: {0}. Use values like 200px, 50%, 2rem, auto.").format(
                frappe.utils.escape_html(value)
            )
        )


# ---------------------------------------------------------------------------
# Cache (Frappe v15/v16 compatible)
# ---------------------------------------------------------------------------

def _get_cache():
    """Return a usable cache handle across Frappe versions."""
    c = getattr(frappe, "cache", None)
    if callable(c):
        try:
            c = c()
        except Exception:
            c = None
    return c


def clear_style_cache(doc=None, method=None):
    cache = _get_cache()
    if cache is None:
        return
    for key in (CACHE_KEY, META_CACHE_KEY):
        try:
            cache.delete_value(key)
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Boot injection
# ---------------------------------------------------------------------------

def add_style_rules_to_boot(bootinfo):
    """Inject active AlphaX Style Rules into bootinfo during boot_session.

    Failures must never block boot; they are logged.
    """
    bootinfo.alphax_style_rules = []
    try:
        cache = _get_cache()
        cached = None
        if cache is not None:
            try:
                cached = cache.get_value(CACHE_KEY)
            except Exception:
                cached = None

        if cached:
            rules = json.loads(cached) if isinstance(cached, (str, bytes)) else cached
        else:
            rules = _fetch_rules()
            if cache is not None:
                try:
                    cache.set_value(CACHE_KEY, json.dumps(rules))
                except Exception:
                    pass

        bootinfo.alphax_style_rules = rules or []
    except Exception:
        frappe.log_error(frappe.get_traceback(), "alphax_form_styler: add_style_rules_to_boot failed")
        bootinfo.alphax_style_rules = []


def _fetch_rules():
    """Fetch all active AlphaX Style Rules from DB (read-only, styling data)."""
    if not frappe.db.table_exists("AlphaX Style Rule"):
        return []

    rules = frappe.get_all(
        "AlphaX Style Rule",
        fields=RULE_FETCH_FIELDS,
        order_by="priority asc, creation asc",
        ignore_permissions=True,  # read-only styling metadata, injected for all desk users
    )
    active = []
    for r in rules:
        for key in ("apply_to", "field_type", "target_element", "fieldname", "doctype_name"):
            if r.get(key) and isinstance(r[key], str):
                r[key] = r[key].strip()
        if frappe.utils.cint(r.get("is_active", 1)):
            active.append(r)
    return active


# ---------------------------------------------------------------------------
# Whitelisted API — read
# ---------------------------------------------------------------------------

@frappe.whitelist()
def get_style_rules():
    """Return all active rules (read-only; used by the desk runtime)."""
    return _fetch_rules()


@frappe.whitelist()
def get_doctype_fields(doctype_name, target_element=None):
    """Fields for the builder picker. Builder is manager-only."""
    frappe.only_for(MANAGER_ROLE)
    if not doctype_name:
        return []
    try:
        meta = frappe.get_meta(doctype_name)
    except Exception:
        return []

    fields = []
    for f in meta.fields:
        if f.fieldtype == "HTML":
            continue
        if target_element == "Section" and f.fieldtype not in ("Section Break", "Tab Break"):
            continue
        if target_element == "Column" and f.fieldtype != "Column Break":
            continue
        if target_element == "Field" and f.fieldtype in LAYOUT_FIELDTYPES:
            continue
        fields.append({
            "fieldname": f.fieldname,
            "label": f.label or f.fieldname,
            "fieldtype": f.fieldtype,
            "is_layout": f.fieldtype in LAYOUT_FIELDTYPES,
        })
    return fields


@frappe.whitelist()
def get_all_doctype_fields_bulk():
    """Bulk field metadata for the builder UI. Manager-only, cached 24h."""
    frappe.only_for(MANAGER_ROLE)

    cache = _get_cache()
    if cache is not None:
        cached = None
        try:
            cached = cache.get_value(META_CACHE_KEY)
        except Exception:
            cached = None
        if cached:
            return cached

    new_data = _generate_meta_payload()

    if cache is not None:
        try:
            cache.set_value(META_CACHE_KEY, new_data, expires_in_sec=86400)
        except Exception:
            pass
    return new_data


def _generate_meta_payload():
    layout_exclude = {"Tab Break", "Section Break"}
    doctypes = frappe.get_all(
        "DocType",
        filters={"in_create": 0, "istable": 0, "issingle": 0, "name": ["!=", "Access Log"]},
        pluck="name",
    )
    result = {}
    for dt in doctypes:
        try:
            meta = frappe.get_meta(dt)
        except Exception:
            continue
        buckets = {"Field": [], "Column": []}
        for f in meta.fields:
            item = (f.fieldname, f.label or f.fieldname, f.fieldtype)
            if f.fieldtype == "Column Break":
                buckets["Column"].append(item)
            elif f.fieldtype not in layout_exclude:
                buckets["Field"].append(item)
        if any(buckets.values()):
            result[dt] = buckets
    return result


# ---------------------------------------------------------------------------
# Whitelisted API — write (System Manager only, no permission bypass)
# ---------------------------------------------------------------------------

def _rule_row(doc):
    row = {f: doc.get(f) for f in RULE_FETCH_FIELDS if f != "name"}
    row["name"] = doc.name
    row["target_element"] = doc.target_element or "Field"
    for key in ("apply_to", "field_type", "target_element", "fieldname", "doctype_name"):
        if row.get(key) and isinstance(row[key], str):
            row[key] = row[key].strip()
    return row


def _normalize_rule_data(rule_data):
    """Map UI selection to apply_to + fieldname for storage."""
    fn = (rule_data.get("fieldname") or "").strip()
    if fn in ("__all__", "*"):
        rule_data["apply_to"] = "All Fields in DocType"
        rule_data["fieldname"] = "__all__"
    elif "," in fn:
        rule_data["apply_to"] = "Multiple Fields in DocType"
    elif fn:
        rule_data["apply_to"] = "Specific Field"
    else:
        rule_data["apply_to"] = "Multiple Fields in DocType"
        rule_data["fieldname"] = ""
    return rule_data


@frappe.whitelist()
def save_style_rule(rule_data):
    """Upsert an AlphaX Style Rule from the Page UI. System Manager only."""
    frappe.only_for(MANAGER_ROLE)

    if isinstance(rule_data, str):
        rule_data = json.loads(rule_data)

    # Drop anything outside the allowed schema (prevents attribute injection).
    name = rule_data.get("name")
    rule_data = {k: v for k, v in rule_data.items() if k in ALLOWED_RULE_FIELDS}
    rule_data = _normalize_rule_data(rule_data)

    if name and frappe.db.exists("AlphaX Style Rule", name):
        doc = frappe.get_doc("AlphaX Style Rule", name)
        doc.update(rule_data)
        doc.save()  # normal permission checks apply
    else:
        doc = frappe.new_doc("AlphaX Style Rule")
        doc.update(rule_data)
        doc.insert()

    clear_style_cache(doc)
    return {"name": doc.name, "rule": _rule_row(doc)}


@frappe.whitelist()
def delete_style_rule(name):
    """Delete an AlphaX Style Rule. System Manager only."""
    frappe.only_for(MANAGER_ROLE)
    frappe.delete_doc("AlphaX Style Rule", name)
    clear_style_cache()
    return {"status": "ok"}


@frappe.whitelist()
def toggle_rule(name, is_active):
    """Toggle active state of a rule. System Manager only."""
    frappe.only_for(MANAGER_ROLE)
    doc = frappe.get_doc("AlphaX Style Rule", name)
    doc.is_active = frappe.utils.cint(is_active)
    doc.save()  # runs validate() + permissions
    clear_style_cache()
    return {"status": "ok"}
