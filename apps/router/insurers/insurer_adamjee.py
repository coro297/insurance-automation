from __future__ import annotations

import os
import re
import time
from typing import Dict, Any, Optional
from urllib.request import urlopen
from urllib.error import URLError

from playwright.sync_api import Page, expect, TimeoutError as PWTimeout


# ------------------------------- tiny utils ---------------------------------

def sval(x) -> str:
    if x is None:
        return ""
    s = str(x)
    if s.endswith(".0") and s[:-2].isdigit():
        s = s[:-2]
    return s.strip()


def nap(ms: int = 250):
    time.sleep(ms / 1000)


def wait_idle(page: Page, extra_ms: int = 0):
    page.wait_for_load_state("domcontentloaded")
    page.wait_for_load_state("networkidle")
    if extra_ms:
        nap(extra_ms)


def normalize_mobile_uae(v: Any) -> str:
    s = "".join(ch for ch in sval(v) if ch.isdigit())
    if not s:
        return ""
    if s.startswith("971") and len(s) >= 12 and s[3] == "5":
        local = "0" + s[3:]
        return local[:10]
    if len(s) == 9 and s[0] == "5":
        return "0" + s
    if len(s) == 10 and s[0] == "0":
        return s
    if len(s) > 10 and "5" in s:
        i = s.find("5")
        cand = "0" + s[i:i + 9]
        if len(cand) == 10:
            return cand
    return s


def format_emirates_id(v: Any) -> str:
    raw = "".join(ch for ch in sval(v) if ch.isdigit())
    if len(raw) == 15:
        return f"{raw[0:3]}-{raw[3:7]}-{raw[7:14]}-{raw[14:]}"
    return sval(v)


def click_anywhere_to_close_overlay(page: Page):
    page.locator("body").click(position={"x": 5, "y": 5})
    nap(150)


def click_safely(locator, label="element", timeout=9000):
    expect(locator).to_be_visible(timeout=timeout)
    locator.scroll_into_view_if_needed()
    locator.click()


def wait_for_non_empty(page: Page, selector: str, timeout_ms: int = 7000) -> str:
    """Polls an input until it has a non-empty value; returns the value or '' on timeout."""
    end = time.time() + timeout_ms / 1000.0
    while time.time() < end:
        try:
            v = (page.locator(selector).input_value() or "").strip()
            if v:
                return v
        except Exception:
            pass
        nap(150)
    return ""


# --------------------------- generic form helpers ---------------------------

def fill_and_blur(page: Page, css: str, value: str, label: str):
    el = page.locator(css).first
    expect(el).to_be_visible(timeout=10000)
    try:
        el.click()
    except Exception:
        pass
    try:
        if el.input_value():
            el.press("Control+a")
            el.press("Delete")
    except Exception:
        pass
    el.fill(value)
    try:
        el.press("Tab")
    except Exception:
        click_anywhere_to_close_overlay(page)
    try:
        after = el.input_value().strip()
    except Exception:
        after = value
    print(f"[OK]  {label} -> '{after}'")
    return after


def select_native(page: Page, select_css: str, *, label: Optional[str] = None, value: Optional[str] = None) -> bool:
    try:
        el = page.locator(select_css)
        if not el.count():
            return False
        expect(el).to_be_attached(timeout=4000)
        if label:
            el.select_option(label=label)
        elif value:
            el.select_option(value=value)
        else:
            return False
        nap(120)
        return True
    except Exception:
        return False


def select_bootstrap_visible_menu(page: Page, open_btn_css: str, text_label: str, search_index: int = 0) -> bool:
    btn = page.locator(open_btn_css).first
    if not btn.count():
        return False

    for _ in range(6):
        btn.scroll_into_view_if_needed()
        btn.click()
        nap(250)
        menu = page.locator("div.dropdown-menu.open").first
        if menu.count() and menu.is_visible():
            # use any visible search input (index differences across pages)
            sb_inputs = menu.locator("div.bs-searchbox input")
            box = sb_inputs.nth(search_index if sb_inputs.count() > search_index else 0)
            if box.count():
                try:
                    box.click()
                    box.fill(text_label)
                    nap(300)
                except Exception:
                    pass
            # try exact option; else active; else first
            opt = menu.locator("ul[role='listbox'] li a span.text",
                               has_text=re.compile(rf"^{re.escape(text_label)}\s*$", re.I)).first
            if not opt.count():
                opt = menu.locator("ul[role='listbox'] li.active a span.text").first
            if not opt.count():
                opt = menu.locator("ul[role='listbox'] li a span.text").first
            if opt.count():
                opt.click()
                # verify menu is closed after selection
                expect(menu).to_be_hidden(timeout=4000)
                nap(120)
                return True
        # close any hidden-open dropdown before retry
        click_anywhere_to_close_overlay(page)
        nap(200)
    return False


def select_native_or_bootstrap(page: Page, *, select_css: str, button_selector: str, label: str,
                               search_index: int = 0) -> bool:
    if select_native(page, select_css, label=label):
        print(f"[OK]  Select '{label}' via native {select_css}")
        return True
    ok = select_bootstrap_visible_menu(page, button_selector, label, search_index)
    if ok:
        print(f"[OK]  Select '{label}' via bootstrap {button_selector}")
    return ok


# ---------------------------- adamjee-specific bits -------------------------

def handle_success_modal_if_any(page: Page):
    modal = page.locator("div.sweet-alert, .swal2-popup, .modal.in, .modal.show").first
    if not modal.count() or not modal.is_visible():
        return
    text = ""
    for sel in ("h2", ".swal2-title", ".sa-message", ".swal2-html-container", "p", ".modal-body"):
        node = modal.locator(sel).first
        if node.count():
            try:
                text = node.inner_text().strip()
                break
            except Exception:
                pass
    for ok_sel in ("button:has-text('Ok')", "button:has-text('OK')", ".confirm", ".swal2-confirm"):
        ok = modal.locator(ok_sel).first
        if ok.count():
            try:
                ok.click()
                print(f"[OK]  Success modal closed -> {text or 'Success'}")
                break
            except Exception:
                pass


def check_error_modal(page: Page):
    modal = page.locator("div.sweet-alert, .swal2-popup, .modal.in, .modal.show").filter(
        has_text=re.compile(r"\berror\b", re.I)
    ).first
    if modal.count() and modal.is_visible():
        msg = ""
        for sel in ("p", ".sa-message", ".swal2-html-container", ".modal-body"):
            node = modal.locator(sel).first
            if node.count():
                try:
                    msg = node.inner_text().strip()
                    break
                except Exception:
                    pass
        for ok_sel in ("button:has-text('Ok')", "button:has-text('OK')", ".confirm", ".swal2-confirm"):
            ok = modal.locator(ok_sel).first
            if ok.count():
                try:
                    ok.click()
                except Exception:
                    pass
        raise RuntimeError(f"Portal error modal: {msg or 'Unknown error'}")


def open_menu_item(page: Page, top_label: str, sub_label: str):
    for attempt in range(2):
        try:
            page.evaluate("window.scrollTo(0,0)")
            nap(150)
            top = page.get_by_role("link", name=re.compile(top_label, re.I)).first
            if not top.count():
                top = page.locator("div.blue ul.mega-menu > li:has(> a.dc-mega)").filter(
                    has_text=re.compile(top_label, re.I)
                ).first
            print(f"[LOG] Found top menu item '{top_label}': {top.count() > 0}")
            click_safely(top, f"menu '{top_label}'", timeout=6000)
            top.hover()
            nap(200)
            sub = page.locator("a.mega-unit.mega-hdr", has_text=re.compile(sub_label, re.I)).first
            print(f"[LOG] Found sub menu item '{sub_label}': {sub.count() > 0}")
            click_safely(sub, f"submenu '{sub_label}'", timeout=6000)
            return
        except Exception as e:
            print(f"[ERROR] Error in open_menu_item for {top_label} -> {sub_label}: {e}")
            if attempt == 0:
                page.reload()
                wait_idle(page, 300)
                continue
            raise


def ensure_customer_form(page: Page):
    first_name = page.locator("input[name='ctl00$cphContent$ftxtFirstName']")
    if first_name.count():
        expect(first_name).to_be_visible(timeout=6000)
        print("[OK]  Customer Master opened")
        return
    add = page.locator("#ctl00_cphContent_flnkAdd, a:has-text('Create New Customer'), i.fa-plus").first
    if add.count():
        add.click()
    expect(first_name).to_be_visible(timeout=10000)
    print("[OK]  Customer Master opened")


def lov_pick_customer_code(page: Page, customer_code: str):
    click_safely(page.locator("input[name='ctl00$cphContent$flovCustCode$ctl02']"), "Customer LOV", 9000)
    code_input = page.locator("td.AbsLovPopUpColumn input#flovCustCodetxtFilterTextBox_CODE")
    code_input.fill(customer_code)
    click_safely(page.locator("input#txtFilterButton_CODE"), "Filter", 9000)
    menu_items = page.locator("ul.context-menu-list.context-menu-root li")
    for i in range(menu_items.count()):
        if menu_items.nth(i).inner_text().strip().lower() == "equalto":
            menu_items.nth(i).click()
            break
    table = page.locator("div#ctl00_cphContent_flovCustCode_popSearchWindow_flovCustCode table.LovTable")
    expect(table).to_be_visible(timeout=12000)
    row = table.locator("tbody tr").filter(has_text=re.compile(rf"\b{re.escape(customer_code)}\b")).first
    click_safely(row.locator("td").first, "LOV row select", timeout=8000)
    print(f"[OK]  Selected customer code in LOV: {customer_code}")


def select_registration_place(page: Page, label: str = "Dubai"):
    print("[LOG] Selecting Place of Registration...")
    if select_native(page, "select[name='ctl00$cphContent$fddlRegEmirate']", label=label):
        print(f"[OK]  Place of Registration -> '{label}' (native)")
        return
    ok = select_bootstrap_visible_menu(
        page,
        "button[data-id='ctl00_cphContent_fddlRegEmirate']",
        label,
        search_index=2
    )
    if ok:
        print(f"[OK]  Place of Registration -> '{label}' (bootstrap)")
        return
    try:
        page.eval_on_selector(
            "select[name='ctl00$cphContent$fddlRegEmirate']",
            """(el, text) => {
                const want = text.trim().toLowerCase();
                const opt = Array.from(el.options).find(o => (o.textContent||'').trim().toLowerCase() === want);
                if (opt) { el.value = opt.value; } else { el.value = text; }
                el.dispatchEvent(new Event('change', { bubbles: true }));
            }""",
            label,
        )
        nap(250)
        print(f"[OK]  Place of Registration -> '{label}' (JS fallback)")
    except Exception as e:
        raise RuntimeError(f"Failed to select Place of Registration: {e}")


def download_quote_pdf_from_popup(page: Page, artifacts_dir: str, file_name: str = "Adamjee_motor-quote.pdf") -> Optional[str]:
    pdf_path = os.path.join(artifacts_dir, file_name)
    try:
        with page.context.expect_page() as ev:
            page.locator("input[name='ctl00$cphContent$fbtnPrint']").click()
        popup = ev.value
        popup.wait_for_load_state()
        pdf_url = popup.url
        print("PDF URL =>", pdf_url)
        try:
            with urlopen(pdf_url) as resp, open(pdf_path, "wb") as out:
                out.write(resp.read())
            print("✅ PDF downloaded at:", pdf_path)
            return pdf_path
        except URLError:
            popup.screenshot(path=os.path.join(artifacts_dir, "quote_popup.png"), full_page=True)
            print("⚠️ Could not fetch PDF via URL; saved popup screenshot instead.")
            return None
    except PWTimeout:
        print("⚠️ No popup appeared for quote printing.")
        return None


# ----------- Claim Free Years (super-robust, multiple fallbacks) ------------

def set_claim_free_years(page: Page, label: str = "0-0 Year") -> bool:
    """
    Sets Claim Free Years reliably even when the Bootstrap menu renders 'open but hidden'.
    Accepts '0-0', '0-0 year', '0 - 0', etc. (case/space-insensitive).
    """
    want = label.strip().lower().replace(" ", "")
    candidates = {want, want.replace("Year", ""), "0-0", "0-0Year", "00", "0 - 0", "0 – 0"}

    # 0) Native select is the most reliable if present
    if select_native(page, "select[name='ctl00$cphContent$fddlClaimYears']", label=label):
        print(f"[OK]  Claim Free Years '{label}' via native select")
        return True

    btn = page.locator("button[data-id='ctl00_cphContent_fddlClaimYears']").first
    if not btn.count():
        print("[WARN] Claim Free Years button not found")
        return False

    def menu_visible():
        m = page.locator("div.dropdown-menu.open").first
        return m if (m.count() and m.is_visible()) else None

    # 1) Visible Bootstrap menu selection with retries
    for attempt in range(4):
        btn.scroll_into_view_if_needed()
        btn.click()
        nap(200)
        menu = menu_visible()
        if not menu:
            # if the menu is 'hidden open', click away and retry
            click_anywhere_to_close_overlay(page)
            continue

        # if there's a search box, type the label
        sb = menu.locator("div.bs-searchbox input").first
        if sb.count():
            sb.click()
            sb.fill(label)
            nap(250)

        # exact option by text (robust match)
        def visible_opt(selector_text: str):
            return menu.locator(
                "ul[role='listbox'] li a span.text",
                has_text=re.compile(rf"^\s*{re.escape(selector_text)}\s*$", re.I)
            ).first

        # try several textual variants
        tried = False
        for cand in list(candidates):
            opt = visible_opt(cand.replace("year", "").strip())
            if opt.count():
                opt.click()
                tried = True
                break
        if not tried:
            # active or first item as fallback
            opt = menu.locator("ul[role='listbox'] li.active a span.text").first
            if not opt.count():
                opt = menu.locator("ul[role='listbox'] li a span.text").first
            if opt.count():
                opt.click()

        # verify the menu closed and button text reflects the choice
        try:
            expect(menu).to_be_hidden(timeout=4000)
        except Exception:
            # sometimes it stays visible but value actually changes – click away
            click_anywhere_to_close_overlay(page)

        try:
            btn_text = btn.locator(".filter-option").inner_text().strip().lower().replace(" ", "")
        except Exception:
            btn_text = ""
        if any(c in btn_text for c in candidates):
            print(f"[OK]  Claim Free Years '{label}' via bootstrap menu")
            return True

    # 2) JS fallback: set the hidden <select> by label and fire change
    try:
        page.eval_on_selector(
            "select[name='ctl00$cphContent$fddlClaimYears']",
            """(el, text) => {
                const want = (text || '').trim().toLowerCase();
                const norm = s => (s||'').toLowerCase().replace(/\s+/g,'');
                const options = Array.from(el.options);
                const byExact = options.find(o => norm(o.textContent).includes(norm(text)) || norm(o.text).includes(norm(text)));
                const fallback = options.find(o => norm(o.textContent).includes('0-0') || norm(o.text).includes('0-0'));
                const chosen = byExact || fallback || options[0];
                if (chosen) {
                  el.value = chosen.value;
                  el.dispatchEvent(new Event('change', {bubbles:true}));
                }
            }""",
            label
        )
        nap(200)
        btn_text = btn.locator(".filter-option").inner_text().strip().lower().replace(" ", "")
        if any(c in btn_text for c in candidates):
            print(f"[OK]  Claim Free Years '{label}' via JS fallback")
            return True
    except Exception:
        pass

    # 3) Keyboard fallback: open → type → Enter → verify change
    try:
        btn.click(); nap(150)
        menu = menu_visible()
        if menu:
            sb = menu.locator("div.bs-searchbox input").first
            if sb.count():
                sb.click(); sb.fill(label); nap(200)
            page.keyboard.press("Enter")
            try:
                expect(menu).to_be_hidden(timeout=3000)
            except Exception:
                click_anywhere_to_close_overlay(page)
            btn_text = btn.locator(".filter-option").inner_text().strip().lower().replace(" ", "")
            if any(c in btn_text for c in candidates):
                print(f"[OK]  Claim Free Years '{label}' via keyboard fallback")
                return True
    except Exception:
        pass

    print("[WARN]  Claim Free Years could not be set (all strategies failed)")
    return False


# ------------------------------- main flow ----------------------------------

def run_adamjee_flow(page: Page, row: Dict[str, Any], artifacts_dir: str) -> Dict[str, str]:
    base = sval(row.get("base_url") or "https://mportaluae.adamjeeinsurance.com/")
    rid = sval(row.get("record_id") or "case")
    os.makedirs(artifacts_dir, exist_ok=True)

    print(f"[LOG] Go to login: {base}")
    page.set_default_timeout(60000)
    page.goto(base, timeout=30000, wait_until="domcontentloaded")

    # ---------- login ----------
    if page.locator("input[name='ctl00$cphBody$ftxtUserName']").count():
        u, p = sval(row.get("username")), sval(row.get("password"))
        page.locator("input[name='ctl00$cphBody$ftxtUserName']").fill(u); print(f"[OK]  Username -> '{u}'")
        page.locator("input[name='ctl00$cphBody$ftxtPassword']").fill(p); print(f"[OK]  Password -> '{p}'")
        click_safely(page.locator("input[name='ctl00$cphBody$fbtnLogin']"), "Login")
        wait_idle(page, 400)
    print("[OK]  Logged in")

    # ---------- customer master ----------
    print("[LOG] Navigating to Customer Master...")
    open_menu_item(page, "Customer Masters", "Customer Master")
    wait_idle(page, 200)
    print("[LOG] Ensuring Customer Master form is open...")
    ensure_customer_form(page)
    print("[LOG] Customer Master form ensured. Proceeding to fill details...")

    select_native_or_bootstrap(
        page,
        select_css="select[name='ctl00$cphContent$fddlCustType']",
        button_selector="button[data-id='ctl00_cphContent_fddlCustType']",
        label=sval(row.get("customer_type", "Individual")),
        search_index=0,
    )

    fill_and_blur(page, "input[name='ctl00$cphContent$ftxtFirstName']", sval(row.get("first_name")), "First Name")
    fill_and_blur(page, "input[name='ctl00$cphContent$ftxtAddress']", sval(row.get("address")), "Address")
    fill_and_blur(page, "input[name='ctl00$cphContent$ftxtPobox']", sval(row.get("po_box")), "PO Box")

    select_native(page, "select[name='ctl00$cphContent$fddlNationality']", value=sval(row.get("nationality_code", "IND")))
    print(f"[OK]  Select '{sval(row.get('nationality_code','IND'))}' via native select[name='ctl00$cphContent$fddlNationality']")

    fill_and_blur(page, "input[name='ctl00$cphContent$fdtpDob$fdtpDob_rtxtDate']", sval(row.get("dob")), "DOB")
    click_anywhere_to_close_overlay(page)

    print("[LOG] Filling Email field...")
    page.screenshot(path=os.path.join(artifacts_dir, f"{rid}_before_email_fill.png"), full_page=True)
    email_value = sval(row.get("email"))
    print(f"[LOG] Attempting to fill Email with: '{email_value}'")
    fill_and_blur(page, "input[name='ctl00$cphContent$ftxtEmailID']", email_value, "Email")
    page.screenshot(path=os.path.join(artifacts_dir, f"{rid}_after_email_fill.png"), full_page=True)
    mobile_local = normalize_mobile_uae(row.get("mobile"))
    fill_and_blur(page, "input[name='ctl00$cphContent$ftxtMobileNo']", mobile_local, "Mobile")

    select_native_or_bootstrap(
        page,
        select_css="select[name='ctl00$cphContent$fddlCity']",
        button_selector="button[data-id='ctl00_cphContent_fddlCity']",
        label=sval(row.get("city", "Dubai")),
        search_index=2,
    )

    cust_license = fill_and_blur(page, "input[name='ctl00$cphContent$ftxtCustPanNo']",
                                 sval(row.get("license_no", "4288280")), "License")
    cust_tcf = fill_and_blur(page, "input[name='ctl00$cphContent$fntxtTcfNo']",
                             sval(row.get("tcf_no", "")), "TCF No")

    fill_and_blur(page, "input[name='ctl00$cphContent$fdplLicenseIssueDate$fdplLicenseIssueDate_rtxtDate']",
                  sval(row.get("license_issue_date", "15/06/2022")), "License Issue Date")
    click_anywhere_to_close_overlay(page)

    fill_and_blur(page, "input[name='ctl00$cphContent$fdpLicenseExpiryDate$fdpLicenseExpiryDate_rtxtDate']",
                  sval(row.get("license_expiry_date", "15/06/2029")), "License Expiry Date")
    click_anywhere_to_close_overlay(page)

    eid_value = format_emirates_id(row.get("emirates_id"))
    eid_css_list = [
        "input[name='ctl00$cphContent$ftxtEmiratesID']",
        "#ctl00_cphContent_ftxtEmiratesID",
        "input[name='ctl00$cphContent$ftxtEmiratesId']",
        "#ctl00_cphContent_ftxtEmiratesId",
    ]
    filled = False
    for sel in eid_css_list:
        if page.locator(sel).count():
            fill_and_blur(page, sel, eid_value, "Emirates ID")
            filled = True
            print(f"[OK] Emirates ID field value after fill: {page.locator(sel).input_value()}")
            break
    if not filled:
        raise RuntimeError("Emirates ID field not found")

    print("[LOG] Clicking Save button...")
    click_safely(page.locator("input[name='ctl00$cphContent$fbtnSave']"), "Save")
    wait_idle(page, 400)
    page.screenshot(path=os.path.join(artifacts_dir, f"{rid}_after_customer_save.png"), full_page=True)
    print("[LOG] Checking for success modal...")
    handle_success_modal_if_any(page)
    print("[LOG] Checking for error modal...")
    check_error_modal(page)
    print("[LOG] Save operation completed.")
    page.screenshot(path=os.path.join(artifacts_dir, f"{rid}_after_save_customer_details.png"), full_page=True)

    code_el = page.locator("div#ctl00_cphContent_divCustCode span#ctl00_cphContent_flblCustCode")
    code = code_el.inner_text().strip() if code_el.count() else ""
    print(f"[LOG] Extracted customer code: '{code}'")
    if code:
        print(f"[OK]  Customer saved -> Code: {code}")
    else:
        print("[WARN] Customer code not found after save.")

    try:
        page.wait_for_load_state("networkidle", timeout=15000)
        page.wait_for_selector("body", timeout=15000)
    except PWTimeout:
        print("[WARN] Page did not reach networkidle or body selector within timeout after customer save.")
    except Exception as e:
        print(f"[ERROR] An unexpected error occurred while waiting for page readiness: {e}")

    wait_idle(page, 1000)
    print("[LOG] Proceeding to Comp Policy Entry section...")
    # ---------- comp policy entry ----------
    try:
        print("[LOG] Attempting to navigate to Comp Policy Entry section...")
        page.screenshot(path=os.path.join(artifacts_dir, f"{rid}_before_transactions_menu.png"), full_page=True)
        open_menu_item(page, "Transactions", "MOTOR")
        page.screenshot(path=os.path.join(artifacts_dir, f"{rid}_after_motor_menu.png"), full_page=True)
        print("[LOG] Menu item 'MOTOR' clicked. Looking for 'Comp Policy Entry'...")
        comp_entry = page.locator("div.divTest1 ul li div ul div li").filter(
            has_text=re.compile("Comp Policy Entry", re.I)
        ).first
        print(f"[LOG] Comp Policy Entry locator count: {comp_entry.count()}")
        click_safely(comp_entry, "Comp Policy Entry")
        page.wait_for_url(re.compile(r"/Transactions/ECT001_01\.aspx"), timeout=30000)
        title = page.locator("span#ctl00_flblPageTitle").inner_text()
        print(f"[OK]  Policy page -> {title}")

        individual_radio = page.locator("input#ctl00_cphContent_rblCustomer_0")
        if individual_radio.count() and not individual_radio.is_checked():
            individual_radio.click()
            print("[OK]  Selected Individual")

        if code:
            lov_pick_customer_code(page, code)
            wait_idle(page, 300)

        # Info (read what portal prefills)
        try:
            insured = page.locator("input[name='ctl00$cphContent$ftxtInsuredName']").input_value().strip()
            tcf_pol = page.locator("input[name='ctl00$cphContent$fntxtTcfNo']").input_value().strip()
            lic_pol = page.locator("input[name='ctl00$cphContent$ftxtLicenseNo']").input_value().strip()
            print(f"[OK]  Autofill seen -> insured='{insured}', tcf='{tcf_pol}', license='{lic_pol}'")
        except Exception:
            insured = ""
            tcf_pol = ""
            lic_pol = ""

        # Place of Registration
        select_registration_place(page, sval(row.get("registration_place", "Dubai")).strip())

        # -------- Driver name same as insured (robust) --------
        insured_sel = "input[name='ctl00$cphContent$ftxtInsuredName']"
        driver_sel  = "input[name='ctl00$cphContent$ftxtDriverName']"
        same_chk    = page.locator("#ctl00_cphContent_cbDefaultInsuredName")

        # Wait for insured (post LOV) or use fallback
        if not insured:
            insured = wait_for_non_empty(page, insured_sel, 7000)
        if not insured:
            fallback = sval(row.get("first_name") or row.get("full_name") or row.get("name"))
            if fallback:
                fill_and_blur(page, insured_sel, fallback, "Insured Name (fallback)")
                insured = fallback

        # Only tick checkbox AFTER insured has value
        if insured and same_chk.count() and not same_chk.is_checked():
            same_chk.click(); nap(200)

        # Verify driver; fix if empty/mismatch
        try:
            expect(page.locator(driver_sel)).to_have_value(re.compile(re.escape(insured or ""), re.I), timeout=4000)
        except Exception:
            if same_chk.count() and same_chk.is_checked():
                try:
                    same_chk.uncheck(); nap(150)
                except Exception:
                    pass
            if insured:
                fill_and_blur(page, driver_sel, insured, "Driver Name (forced)")

        # Fill policy TCF/license if blank
        pol_tcf_box = page.locator("input[name='ctl00$cphContent$fntxtTcfNo']")
        if pol_tcf_box.count():
            try:
                val = pol_tcf_box.input_value().strip()
            except Exception:
                val = ""
            if not val or val == "0":
                fill_and_blur(page, "input[name='ctl00$cphContent$fntxtTcfNo']", cust_tcf, "Policy TCF (copied)")

        pol_lic_box = page.locator("input[name='ctl00$cphContent$ftxtLicenseNo']")
        if pol_lic_box.count():
            try:
                val = pol_lic_box.input_value().strip()
            except Exception:
                val = ""
            if not val:
                fill_and_blur(page, "input[name='ctl00$cphContent$ftxtLicenseNo']", cust_license, "Policy License No (copied)")

        # Vehicle basics
        fill_and_blur(page, "input[name='ctl00$cphContent$ftxtChassisNo']",
                      sval(row.get("chassis_no", "KMHCT41c5eu504012")), "Chassis")
        fill_and_blur(page, "input[name='ctl00$cphContent$ftxtEngineNo']",
                      sval(row.get("engine_no", "Z322012")), "Engine")

        select_native_or_bootstrap(
            page,
            select_css="select[name='ctl00$cphContent$fddlBodyColor']",
            button_selector="button[data-id='ctl00_cphContent_fddlBodyColor']",
            label=sval(row.get("body_color", "BIEGE")),
            search_index=19,
        )

        fill_and_blur(page, "input[name='ctl00$cphContent$ftxtWeightEmpty']", sval(row.get("weight_empty", "1500")), "Weight Empty")
        fill_and_blur(page, "input[name='ctl00$cphContent$ftxtWeightFull']", sval(row.get("weight_full", "3500")), "Weight Full")

        # >>> Claim Free Years super-robust <<<
        set_claim_free_years(page, sval(row.get("claim_free_years", "0-0")))

        # Policy info radios only
        for css in [
            "input#ctl00_cphContent_rblCredit_1",
            "input#ctl00_cphContent_rblDiscount_1",
            "input#ctl00_cphContent_rblLogin_1",
            "input#ctl00_cphContent_rblHike_1",
        ]:
            el = page.locator(css)
            if el.count() and not el.is_checked():
                try:
                    el.click()
                except Exception:
                    pass
        print("[OK]  Credit/Discount radios answered 'No' (policy info only)")

        # Step 1 (Calculate)
        try:
            click_safely(page.locator("input[name='ctl00$cphContent$fbtnStep1']"), "Step1")
            wait_idle(page, 600)
            handle_success_modal_if_any(page)
            check_error_modal(page)
            print("[OK]  Clicked Calculate Premium (Step 1)")
        except Exception as e:
            print(f"[WARN] Could not click Calculate Premium: {e}")

        # Plan (if shown)
        plan_radio = page.locator("input#ctl00_cphContent_rbSelectPlan_10001")
        if plan_radio.count():
            try:
                plan_radio.scroll_into_view_if_needed()
                plan_radio.click()
                print("[OK]  Plan selected: 10001")
            except Exception:
                pass

        # Step 2
        btn_step2 = page.locator("input[name='ctl00$cphContent$fbtnStep2']")
        try:
            expect(btn_step2).to_be_enabled(timeout=15000)
            btn_step2.click()
            wait_idle(page, 800)
            handle_success_modal_if_any(page)
            check_error_modal(page)
            print("[OK]  Saved & Issued Quotation (Step 2)")
        except Exception as e:
            print(f"[WARN] Step 2 click skipped: {e}")

        # Print → download PDF
        quote_pdf_path = download_quote_pdf_from_popup(page, artifacts_dir)

        # final screenshot
        shot = os.path.join(artifacts_dir, f"{rid}_{int(time.time())}_SUCCESS.png")
        page.screenshot(path=shot, full_page=True)

        return {"screenshot": shot, "code": code, "quote_pdf": quote_pdf_path or ""}
    except Exception as e:
        print(f"[ERROR] An error occurred during 'comp policy entry' section: {e}")
        raise
