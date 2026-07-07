# AlphaX Form Styler

**Neotec Integrated Solution · AlphaX product line**

No-code form layout styling for **Frappe v15 / v16** and **ERPNext**. Customize field width, height, background color, label and text colors, and hover effects for any DocType form directly from a visual builder — no client scripts, no custom CSS files.

Security-hardened fork of the MIT-licensed [Form Styler](https://github.com/raisulislam0/form_styler) by Raisul Islam.

## What's different in the AlphaX fork

- **Role enforcement** — all write endpoints (`save_style_rule`, `delete_style_rule`, `toggle_rule`) and builder metadata endpoints require **System Manager**. The original exposed these to any logged-in user with `ignore_permissions=True`.
- **CSS injection barrier** — every color and dimension value is validated server-side against strict patterns (hex / rgb / named colors; numeric sizes with whitelisted units). Free-form CSS can no longer reach the global style block rendered for every desk user.
- **Field-name sanitization** — fieldnames used in client-side selectors are restricted to a safe charset.
- **No permission bypass on writes** — `ignore_permissions=True` removed from save/delete; normal DocPerm checks apply.
- **No manual `frappe.db.commit()`** — relies on Frappe's request lifecycle.
- **Bug fixes** — removed phantom `section_width`/`section_height` columns from the rule fetch (crashed boot injection silently); unified the boot key (`alphax_style_rules`) that was inconsistent between two runtime code paths.
- **Attribute-injection guard** — Page-UI upserts are filtered against an allowed-field whitelist before `doc.update()`.
- Rebranded DocType (**AlphaX Style Rule**), module, page (`/app/alphax-form-styler`), and asset paths — installs cleanly alongside or instead of the original.

## Install (bench / Frappe Cloud)

```bash
bench get-app https://github.com/YOUR_ORG/alphax_form_styler.git
bench --site YOUR_SITE install-app alphax_form_styler
bench --site YOUR_SITE migrate
bench --site YOUR_SITE clear-cache
```

On **Frappe Cloud**: add the GitHub repo to your Bench Group → Apps, deploy, then install on the site. No build step required (plain JS/CSS assets).

Hard-refresh the desk (`Ctrl+Shift+R`) after install.

## Usage

1. Open **AlphaX Form Styler** from the Awesomebar (System Manager only).
2. **＋ New Rule** → choose Apply To:
   - **All Fields in DocType** + DocType (e.g. `Sales Invoice`)
   - **Specific Field** + DocType + fieldname
   - **Multiple Fields in DocType** + comma-separated fieldnames
   - **By Field Type** (applies across every form)
3. Set widths, colors, hover effect → **Save Rule** → **Reload Rules**.
4. Open the target form; styles apply on refresh.

Rules are cached in Redis and injected at boot; the cache clears automatically on any rule change.

## How it works

1. `AlphaX Style Rule` records are stored in the database and validated/sanitized server-side.
2. `extend_bootinfo` injects active rules into `frappe.boot.alphax_style_rules` (Redis-cached).
3. On form refresh the runtime matches rules against `frm.fields_dict` and applies inline styles plus a small global CSS block for column/hover effects.

## License

MIT — see `license.txt`. Original work © Raisul Islam; AlphaX fork © Neotec Integrated Solution.
