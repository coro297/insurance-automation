print("!!! EXECUTING LATEST VERSION OF insurer_methaq.py !!!")
import os
import re
import time
from typing import Dict, Any, Optional
from urllib.request import urlopen
from urllib.error import URLError
from playwright.sync_api import Page, expect, TimeoutError as PWTimeout

# ================= small utils =================
def sval(x) -> str:
    if x is None:
        return ""
    s = str(x)
    if s.endswith(".0") and s[:-2].isdigit():
        s = s[:-2]
    return s.strip()

def nap(ms=250):
    time.sleep(ms/1000)

def wait_idle(page: Page, extra_ms: int = 0):
    for _ in range(2):
        try:
            page.wait_for_load_state("domcontentloaded")
            page.wait_for_load_state("networkidle")
            break
        except Exception:
            pass
    if extra_ms: nap(extra_ms)

def click_safely(locator, label="element", timeout=10000):
    expect(locator).to_be_visible(timeout=timeout)
    locator.scroll_into_view_if_needed()
    locator.click()

def type_slow(locator, text: str, delay_ms: int = 60):
    locator.click()
    locator.type(text, delay=delay_ms)

def close_any_mui_menu(page: Page):
    page.keyboard.press("Escape"); nap(120)

def select_from_listbox_by_text(page: Page, list_container_css: str, target_text: str, fallback_contains=False, timeout=8000):
    for i in range(3):
        try:
            expect(page.locator(list_container_css)).to_be_visible(timeout=timeout)
            page.wait_for_timeout(500)
            items = page.locator(f"{list_container_css} li")
            expect(items.first).to_be_visible(timeout=timeout)
            exact = items.filter(has_text=re.compile(rf"^{re.escape(target_text)}$", re.I)).first
            if exact.count() and exact.is_visible():
                exact.click(force=True); return True
            if fallback_contains:
                contains = items.filter(has_text=re.compile(re.escape(target_text), re.I)).first
                if contains.count() and contains.is_visible():
                    contains.click(force=True); return True
            items.first.click(force=True)
            return True
        except Exception as e:
            if i == 2:
                raise e
            close_any_mui_menu(page)
            page.locator(list_container_css).click()

def safe_set_input_value(locator, value: str, label: str):
    try:
        locator.click()
    except Exception:
        pass
    try:
        locator.press("Control+a"); locator.press("Delete")
    except Exception:
        pass
    locator.fill(value)
    try: locator.press("Tab")
    except Exception: pass
    try:
        print(f"[OK]  {label} -> '{locator.input_value()}'")
    except Exception:
        print(f"[OK]  {label} -> '{value}'")

def download_pdf_from_new_tab(page: Page, trigger, artifacts_dir: str, file_name: str) -> Optional[str]:
    pdf_path = os.path.join(artifacts_dir, file_name)
    try:
        with page.context.expect_page() as newp:
            trigger()
        popup = newp.value
        popup.wait_for_load_state("domcontentloaded")
        pdf_url = popup.url
        print("PDF URL =>", pdf_url)
        try:
            with urlopen(pdf_url) as resp, open(pdf_path, "wb") as out:
                out.write(resp.read())
            print("✅ PDF downloaded:", pdf_path)
            return pdf_path
        except URLError:
            popup.screenshot(path=os.path.join(artifacts_dir, "methaq_quote_popup.png"), full_page=True)
            print("⚠️ Could not fetch PDF via URL; saved popup screenshot instead.")
            return None
    except PWTimeout:
        print("⚠️ No popup appeared for quote printing.")
        return None

# ================= helpers to repair mis-ordered CSV =================
def _looks_url(s: str) -> bool:
    return s.lower().startswith("http://") or s.lower().startswith("https://")

def _looks_email(s: str) -> bool:
    return "@" in s and "." in s

def normalize_row_fields(row: Dict[str, Any]) -> Dict[str, Any]:
    base = sval(row.get("base_url"))
    user = sval(row.get("username"))
    pwd  = sval(row.get("password"))
    rid  = sval(row.get("record_id"))
    contact_email = sval(row.get("email"))  # contact email column

    # 1) Repair base_url <-> username swaps
    if not _looks_url(base) and _looks_url(user):
        base, user = user, base
    if not _looks_url(base) and _looks_url(rid):
        base = rid
    if _looks_email(base) and not _looks_email(user):
        base, user = user, base

    # 2) Ensure login username is an email
    if not _looks_email(user):
        if _looks_email(contact_email):
            user = contact_email
        elif _looks_email(pwd):
            # extremely defensive: password looks like email → swap
            user, pwd = pwd, user

    row["base_url"] = base
    row["username"] = user
    row["password"] = pwd
    return row


# ================= main flow =================
def run_methaq_flow(page: Page, row: Dict[str, Any], artifacts_dir: str) -> Dict[str, str]:
    page.on("dialog", lambda dialog: dialog.accept())
    row = normalize_row_fields(row)

    base = sval(row.get("base_url"))
    rid  = sval(row.get("record_id") or "case")
    os.makedirs(artifacts_dir, exist_ok=True)
    page.set_default_timeout(60000)

    if not _looks_url(base):
        raise RuntimeError(f"Base URL is invalid: '{base}'")

    # ---------- Login ----------
    print(f"[LOG] Go to login: {base}")
    page.goto(base, wait_until="domcontentloaded")
    wait_idle(page, 200)

    email = page.locator("input[type='email']")
    pwd   = page.locator("input[type='password']")
    login = page.locator("button[type='submit']")

    safe_set_input_value(email, sval(row.get("username")), "Username (email)")
    safe_set_input_value(pwd, sval(row.get("password")), "Password")
    click_safely(login, "Login")

    # Post-login verification
    try:
        # Wait for a reliable element that appears only after login.
        # The side menu is a good candidate.
        side_menu_button = page.locator("div.mui-w46raj span.mui-1jtgn41").first
        expect(side_menu_button).to_be_visible(timeout=30000)
        print("[OK]  Logged in successfully (verified by side menu).")
    except Exception as e:
        page.screenshot(path=os.path.join(artifacts_dir, f"{rid}_login_failure.png"), full_page=True)
        raise RuntimeError(f"Login failed. Could not find post-login element (side menu). Error: {e}")

    wait_idle(page, 300)

    # ---------- Side menu → Proposals → Add ----------
    try:
        side = page.locator("div.mui-w46raj span.mui-1jtgn41").first
        click_safely(side, "Side menu")
    except Exception:
        pass
    page.wait_for_load_state("networkidle")
    proposals = page.locator("div.mui-10ert6x span.mui-1jtgn41", has_text=re.compile(r"Proposals", re.I)).first
    click_safely(proposals, "Proposals")
    nap(300)

    add_btn = page.locator("//button[normalize-space(text())='Add']").first
    click_safely(add_btn, "Add")
    wait_idle(page, 300)

    # ---------- Type of Ownership = Individual ----------
    own_dd = page.locator("//div[@aria-labelledby='typeOfOwnership']").first
    click_safely(own_dd, "Type of Ownership")
    select_from_listbox_by_text(page, "div.mui-vuebfs ul:has-text('Individual')", "Individual", fallback_contains=True)
    close_any_mui_menu(page)

    # ---------- Optional uploads ----------
    def maybe_upload(label_for, csv_key):
        pth = sval(row.get(csv_key))
        if not pth:
            return
        try:
            up = page.locator(f"label[for='{label_for}']").first
            expect(up).to_be_visible(timeout=5000)
            up.set_input_files(pth)
            print(f"[OK]  Uploaded {csv_key} -> {pth}")
        except Exception as e:
            print(f"[WARN] Upload {csv_key} skipped: {e}")

    # This function is defined here to have access to the `page` and `expect` objects
    def upload_and_scan(label_for, front_key, back_key, scan_button_index, doc_name, field_to_check_locator):
        maybe_upload(label_for, front_key)
        maybe_upload(label_for, back_key)
        try:
            scan_button = page.locator("button.mui-by7hu9").nth(scan_button_index)

            # 1. Wait for the button to be visible, as requested.
            print(f"[LOG] Waiting for {doc_name} scan button to appear...")
            scan_button.wait_for(state='visible', timeout=20000)
            print(f"[LOG] Scan button for {doc_name} is visible.")

            # 2. Click the button. Playwright's click automatically waits for it to be enabled.
            print(f"[LOG] Clicking scan button for {doc_name}...")
            scan_button.click(timeout=20000) # This will wait until the button is clickable
            print(f"[OK] Clicked Scan button for {doc_name}.")

            # --- BRUTE FORCE WAIT ---
            print("[LOG] Starting 15-second hard wait for OCR processing...")
            page.wait_for_timeout(15000)
            print("[LOG] Finished 15-second wait.")

        except Exception as e:
            print(f"[WARN] The scan process for {doc_name} failed: {e}")

    # --- Upload and Scan Documents Sequentially ---
    upload_and_scan("emiratesId", "eid_front", "eid_back", 0, "Emirates ID", page.locator("input[name='fullName']"))
    upload_and_scan("drivingLicense", "dl_front", "dl_back", 1, "Driving License", page.locator("//input[@id='licenceNo']"))
    upload_and_scan("registrationCard", "mulkiya_front", "mulkiya_back", 2, "Registration Card", page.locator("//input[@id='chassisNo']"))

    # ---------- Personal / contact ----------
    full_name = page.locator("input[name='fullName']").first
    if full_name.count():
        try:
            print("[OK]  Full Name (read):", full_name.input_value())
        except Exception:
            pass

    # DOB is auto-filled by website OCR, so we skip filling it to avoid errors.
    print("[LOG] Skipping DOB fill as it is auto-filled by the website.")

    try:
        genders = page.locator("//div[@role='radiogroup']/label").all()
        for g in genders:
            if re.search(r"\bMale\b", g.inner_text(), re.I):
                g.click(); print("[OK]  Gender -> Male"); break
    except Exception:
        pass

    try:
        marital = page.locator("//div[@id='maritalStatus']").first
        marital.click()
        select_from_listbox_by_text(page, "div.mui-vuebfs ul:has-text('Married')", sval(row.get("marital_status") or "Married"), True)
        close_any_mui_menu(page)
        print("[OK]  Marital Status selected")
    except Exception:
        pass

    mobile = page.locator("input.intl-phone-input").first
    if mobile.count():
        mob9 = re.sub(r"\D+", "", sval(row.get("mobile") or "0523781053"))
        mob9 = mob9[-9:] if len(mob9) >= 9 else mob9
        mobile.click(force=True); type_slow(mobile, mob9)
        print(f"[OK]  Mobile -> '{mob9}'")

    email_in = page.locator("//input[@id='email']").first
    if email_in.count():
        safe_set_input_value(email_in, sval(row.get("email") or "qc@autotradetech.com"), "Email")

    try:
        source = page.locator("//div[@id='source']").first
        source.click()
        select_from_listbox_by_text(page, "div.mui-vuebfs ul:has-text('Friend')", sval(row.get("source") or "Friend Referral"), True)
        close_any_mui_menu(page)
        print("[OK]  Source selected")
    except Exception:
        pass

    # ---------- Emirates ID details (optional) ----------
    try:
        eid_label = page.locator("//span[normalize-space(text())='Emirates Id details']").first
        if eid_label.count(): eid_label.click() 
    except Exception: pass

    # Optional license / TCF
    def maybe_fill(sel_xpath, value, name):
        if not value: 
            # print(f"[SKIP] {name}: No value provided.")
            return
        try:
            loc = page.locator(sel_xpath).first
            if not loc.count():
                # print(f"[SKIP] {name}: Field not found.")
                return

            # Check if the field is disabled or already has a value
            if not loc.is_enabled() or (loc.input_value() or "").strip():
                # print(f"[SKIP] {name}: Field is disabled or already has value '{loc.input_value()}'.")
                return
            
            # If we are here, the field is empty and enabled, so fill it.
            safe_set_input_value(loc, value, name)

        except Exception as e:
            print(f"[WARN] Failed to fill {name}: {e}")

    tcf = sval(row.get("tcf_no"))
    lic = sval(row.get("license_no"))
    lic_issue = sval(row.get("license_issue_date"))
    lic_exp   = sval(row.get("license_expiry_date"))

    maybe_fill("//input[@id='dlTcNo']", tcf, "TCF number")
    maybe_fill("//input[@id='licenceNo']", lic, "License number")
    maybe_fill("//label[normalize-space(text())='Driving license Issue ']/following::input[1]", lic_issue, "License Issue")
    maybe_fill("//label[normalize-space(text())='Driving license expiry ']/following::input[1]", lic_exp, "License Expiry")

    # ---------- Insurance section ----------
    try:
        ins_type = page.locator("//div[@id='insuranceType']").first
        ins_type.click()
        select_from_listbox_by_text(page, "div.mui-vuebfs ul:has-text('Comprehensive')", sval(row.get("insurance_type") or "Comprehensive"), True)
        close_any_mui_menu(page)
        print("[OK]  Insurance Type = Comprehensive")
    except Exception:
        pass

    # try:
    #     no_claims = page.locator("//div[@id='yearOfNoClaim']").first
    #     no_claims.click()
    #     cfy = sval(row.get("claim_free_years") or "0")
    #     target = f"{cfy} Year" if cfy == "1" else f"{cfy} Years"
    #     ok = select_from_listbox_by_text(page, "div.mui-vuebfs ul:has-text('Year')", target, True)
    #     if not ok:
    #         select_from_listbox_by_text(page, "div.mui-vuebfs ul:has-text('Year')", "0-0 year", True)
    #     close_any_mui_menu(page)
    #     print(f"[OK]  Year of No Claim -> {cfy}")
    # except Exception as e:
    #     print(f"[WARN] Could not select Year of No Claim: {e}")

    pol_start = sval(row.get("policy_start_date"))
    if pol_start:
        maybe_fill("//span[normalize-space(text())='Policy Start Date']/following::input[1]", pol_start, "Policy Start Date")

    # ---------- Upload Passing Paper (IGNORED as per user request) ----------

    # ---------- Generate Quote ----------
    try:
        gen_btn = page.locator("//button[normalize-space(text())='Generate']").first
        print("[LOG] Attempting to click Generate button...")
        gen_btn.scroll_into_view_if_needed()
        nap(500)
        gen_btn.focus()
        nap(200)
        gen_btn.dispatch_event('click')
        print("[OK] Dispatched click event to Generate button.")
    except Exception as e:
        raise RuntimeError(f"Could not click Generate: {e}")

    try:
        nap(1500)
        first_chk = page.locator("span.mui-1i5ii7d").first
        click_safely(first_chk, "Quote row checkbox")
    except Exception:
        print("[WARN] Quote row checkbox not found, continuing…")

    quote_pdf_path = None
    try:
        share_btn = page.locator("button.mui-1tcctsy").nth(2)
        click_safely(share_btn, "Share Quote")
        nap(800)

        pdf_btn = page.locator("//span[contains(text(),'Download PDF')]").first
        with page.expect_download(timeout=15000) as d:
            pdf_btn.click()
        download = d.value
        quote_pdf_path = os.path.join(artifacts_dir, "Methaq_motor-quote.pdf")
        download.save_as(quote_pdf_path)
        print("✅ PDF downloaded (native):", quote_pdf_path)
    except Exception:
        try:
            pdf_btn = page.locator("//span[contains(text(),'Download PDF')]").first
            quote_pdf_path = download_pdf_from_new_tab(page, lambda: pdf_btn.click(), artifacts_dir, "Methaq_motor-quote.pdf")
        except Exception as e:
            print(f"[WARN] PDF download failed: {e}")
            quote_pdf_path = None

    shot = os.path.join(artifacts_dir, f"{rid}_{int(time.time())}_SUCCESS.png")
    page.screenshot(path=shot, full_page=True)

    return {"screenshot": shot, "quote_pdf": quote_pdf_path or ""}
