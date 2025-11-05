import os, re, ssl, urllib.request, time
from typing import Dict
from playwright.sync_api import Page, TimeoutError

BASE_URL = "https://portal.dni.ae/Web/sign-in"
DEFAULT_SCHEME = "(65S) Comprehensive Standard (For Vehicle Value Up To 250,000)"
THINK_MS = 250




def _pause(ms=THINK_MS): time.sleep(ms/1000.0)

def _normalize_mobile(m: str) -> str:
    m = (m or "").strip()
    digits = "".join(ch for ch in m if ch.isdigit())
    if not digits: return m
    if len(digits) == 9: return "0" + digits
    if len(digits) == 10 and not digits.startswith("0"): return "0" + digits[-9:]
    return digits if digits.startswith("0") else m

def _coerce_contacts(row: Dict) -> Dict:
    e = str(row.get("email","") or "").strip()
    m = str(row.get("insured_mobile","") or "").strip()
    eid = str(row.get("emirates_id","") or "").strip()
    # If email accidentally contains EID, fix mapping
    if e.startswith("784-") or re.fullmatch(r"\d{3}-\d{4}-\d{7}-\d", e or ""):
        if not eid: eid = e
        e = ""
    # If mobile/email swapped
    if "@" in m and "@" not in e:
        e, m = m, e
    if e and "@" not in e:
        e = ""
    row["email"] = e
    row["insured_mobile"] = _normalize_mobile(m)
    row["emirates_id"] = eid or row.get("emirates_id","")
    return row

def _is_input_filled(page: Page, sel: str) -> bool:
    try:
        return bool((page.locator(sel).input_value() or "").strip())
    except Exception:
        return False

def _safe_fill(page: Page, sel: str, value: str, label: str):
    if not value: return
    if _is_input_filled(page, sel):
        print(f"[SKIP] {label}: already filled")
        return
    page.locator(sel).click(); _pause(120)
    page.locator(sel).fill(str(value)); _pause(150)
    print(f"[OK]  {label} -> '{value}'")

def _panel_click_exact_or_first(page: Page, text: str) -> bool:
    opt = page.locator(f"//mat-option//span[normalize-space()='{text}']").first
    if opt.count():
        opt.click(); _pause(); return True
    try:
        page.locator("div.cdk-overlay-pane mat-option").first.click(); _pause()
        return True
    except Exception:
        return False

def _panel_select(page: Page, open_sel: str, value: str, label: str):
    if not value: return
    try:
        host = page.locator(open_sel)
        if host.locator(".mat-select-value-text").count():
            shown = host.locator(".mat-select-value-text").inner_text().strip()
            #"find country ...",
            if shown and shown.lower() not in ("find option ...","find plate category ...","find vehicle color ..."):
                print(f"[SKIP] {label}: already '{shown}'"); return
    except Exception: pass
    page.locator(open_sel).click(); _pause(150)
    if not _panel_click_exact_or_first(page, value):
        print(f"[WARN] {label}: no option found")
    else:
        print(f"[OK]  {label} -> '{value}'")

def _searchable_select(page: Page, open_sel: str, ph: str, value: str, label: str):
    if not value: return
    try:
        host = page.locator(open_sel)
        if host.locator(".mat-select-value-text").count():
            shown = host.locator(".mat-select-value-text").inner_text().strip()
            #"find country ...",
            if shown and shown.lower() not in ("find option ...","find plate category ...","find vehicle color ..."):
                print(f"[SKIP] {label}: already '{shown}'")
                return
    except Exception: pass

    page.locator(open_sel).click(); _pause(150)
    inp = page.locator(f"div.cdk-overlay-container input[placeholder='{ph}']")
    try:
        inp.wait_for(state="visible", timeout=10000)
        el = inp.element_handle()
        page.evaluate("el => { el.value=''; el.dispatchEvent(new Event('input',{bubbles:true})) }", el)
        page.evaluate("el => el.focus()", el)
        page.evaluate(f"el => {{ el.value = '{value}'; el.dispatchEvent(new Event('input',{{bubbles:true}})) }}", el)
    except Exception:
        # fallback fill
        try: inp.fill(value)
        except Exception: pass
    _pause(250)
    if not _panel_click_exact_or_first(page, value):
        print(f"[WARN] {label}: exact '{value}' not found, picked first option")
    else:
        print(f"[OK]  {label} -> '{value}'")



def _upload(page: Page, label_for: str, path, label: str):
    if not path: print(f"[SKIP] {label}: empty path"); return
    if not isinstance(path, (str, os.PathLike)): print(f"[SKIP] {label}: invalid path type"); return
    path = str(path).strip()
    if not path or not os.path.exists(path):
        print(f"[SKIP] {label}: path not found -> {path}"); return
    print(f"[LOG] Upload {label}: {path}")
    page.locator(f"label[for='{label_for}']").set_input_files(path)
    _pause(800)
    print(f"[OK]  {label} uploaded")

def _click_vehicle_modified(page: Page, value: str):
    val = (value or "No").strip().lower()
    label = "Yes" if val in ("yes","y","true","1") else "No"
    rb = page.locator(f"mat-radio-button:has-text('{label}')").first
    rb.scroll_into_view_if_needed(); _pause(120)
    try:
        rb.click(); _pause(150)
        print(f"[OK]  Vehicle Modified -> {label}")
    except Exception:
        rb.locator("label, .mat-radio-label-content, span").first.click()
        print(f"[OK]  Vehicle Modified -> {label} (fallback)")

def _ensure_license(page: Page, value: str):
    sel = "input[formcontrolname='d_driv_lic_num']"
    if not value: return
    for attempt in range(1, 5):
        cur = (page.locator(sel).input_value() or "").strip()
        if cur == str(value).strip():
            if attempt > 1: print(f"[OK]  License Number restored -> '{value}'")
            return
        page.locator(sel).click(); _pause(120)
        page.locator(sel).fill(str(value)); _pause(250)
        print(f"[SET] License Number (attempt {attempt}) -> '{value}'")
    if (page.locator(sel).input_value() or "").strip() != str(value).strip():
        print("[WARN] License Number still not sticking")

def _wait_click_update_quote(page: Page):
    print("[LOG] Wait for loading spinner to disappear")
    # Wait for the 'Loading' text to disappear
    try:
        page.wait_for_selector("text=Loading", state="hidden", timeout=30000)
        print("[OK] Loading text disappeared.")
    except TimeoutError:
        print("[WARN] Loading text did not disappear within timeout.")

    print("[LOG] Wait & click Update Quote")
    update_quote_button = page.locator("button:has-text('Update Quote')").first
    page.screenshot(path=os.path.join(artifacts_dir, "debug_screenshot_before_update_quote_wait.png")) # New screenshot
    update_quote_button.wait_for(state="visible", timeout=30000)
    try:
        update_quote_button.click(force=True); _pause(800)
    except Exception as e:
        print(f"[WARN] Error clicking Update Quote button: {e}")
        # Fallback: try clicking again after a short pause
        _pause(2000)
        update_quote_button.click(force=True); _pause(800)
    print("[OK]  Update Quote clicked")

def _download_from_print_tab(new_page: Page, dest_path: str):
    # Try clicking a download control. Use a few likely selectors.
    candidates = [
        "button[aria-label*='download' i]",
        "button:has-text('Download')",
        "button:has(mat-icon), mat-icon:has-text('download')",
        "a[download]",
    ]
    # If the viewer exposes a download, capture via expect_download
    try:
        for sel in candidates:
            if new_page.locator(sel).count():
                with new_page.expect_download(timeout=8000) as d:
                    new_page.locator(sel).first.click()
                dl = d.value
                dl.save_as(dest_path)
                print(f"[OK]  PDF saved via viewer: {dest_path}")
                return True
    except Exception:
        pass

    # Fallback: direct URL GET (as before)
    try:
        url = new_page.url
        import urllib.request as ur
        ur.urlretrieve(url, dest_path)
        print(f"[OK]  PDF saved via URL: {dest_path}")
        return True
    except Exception:
        try:
            ctx = ssl._create_unverified_context()
            with urllib.request.urlopen(new_page.url, context=ctx) as resp, open(dest_path, "wb") as out:
                out.write(resp.read())
            print(f"[OK]  PDF saved via URL (unverified SSL): {dest_path}")
            return True
        except Exception as e2:
            print(f"[WARN] PDF download failed: {e2}")
            return False

def set_date_with_js(page: Page, selector: str, date_str: str, label: str):
    if not date_str:
        return
    print(f"[LOG] Setting {label} to '{date_str}' using JavaScript.")
    page.evaluate(
        """(args) => {
            const [sel, val] = args;
            const el = document.querySelector(sel);
            if (el) {
                el.value = val;
                el.dispatchEvent(new Event('input', { bubbles: true }));
                el.dispatchEvent(new Event('change', { bubbles: true }));
                el.dispatchEvent(new Event('blur', { bubbles: true }));
            }
        }""",
        [selector, date_str]
    )
    _pause(500) # wait a bit for any UI updates
    try:
        filled_value = page.locator(selector).input_value()
        if filled_value == date_str:
            print(f"[OK]  {label} -> '{filled_value}' (verified).")
        else:
            print(f"[WARN] {label} value did not stick. Expected '{date_str}', got '{filled_value}'.")
    except Exception as e:
        print(f"[WARN] Could not verify {label} value: {e}")



def run_dni_flow(page: Page, row: Dict, artifacts_dir: str) -> Dict[str, str]:
    row = _coerce_contacts(row)
    out = {}

    # -------- login --------
    print(f"[LOG] Go to login: {row.get('base_url', BASE_URL)}")
    try:
        page.goto(row.get("base_url", BASE_URL), timeout=60000)
    except TimeoutError:
        print("[FAIL] Page did not load within 60 seconds. Check network or website availability.")
        raise # Re-raise the exception to stop the flow
    page.set_default_timeout(60000)

    print("[LOG] Login + captcha")
    page.locator("input[id='email']").fill(row.get("username","")); _pause()
    page.locator("input[id='password']").fill(row.get("password","")); _pause()
    cap_txt = page.locator("mat-form-field label").nth(2).inner_text()
    m = re.search(r"(\d+)\s*\+\s*(\d+)", cap_txt or "")
    ans = str(int(m.group(1))+int(m.group(2))) if m else "0"
    page.locator("input[id='answer']").fill(ans); _pause()
    page.locator("button.mat-primary").click()
    page.locator("div.text-xl.font-semibold.tracking-tight.leading-7").wait_for()
    # Dismiss modal by targeting OK button
    print("[OK]  Logged in")

    # -------- nav --------

    # -------- dismiss SweetAlert2 popup (trade license expiry, etc.) --------
    print("[LOG] Checking for SweetAlert2 popup...")
    try:
        # Wait a moment to let popup appear (if any)
        _pause(1000)
        swal_ok = page.locator("button.swal2-confirm.swal2-styled")
        if swal_ok.is_visible():
            swal_ok.click()
            _pause(500)
            print("[OK] SweetAlert2 popup dismissed.")
        else:
            print("[OK] No popup found.")
    except Exception as e:
        print(f"[WARN] Could not dismiss SweetAlert2 popup automatically: {e}")


    print("[LOG] Navigate: Products -> Individua -> Motor")
    for el in page.locator("div.fuse-horizontal-navigation-item-title span").all():
        if el.inner_text().strip().lower() == "products":
            el.click(); break
    _pause(400)



    page.locator("text=Individua").click(); _pause(400)
    page.get_by_text("Motor", exact=True).click(); _pause(600)

    # -------- scheme --------
    want_code = "65S"
    exact_text = (row.get("dni_scheme"))
    print(f"{exact_text}")
    print(f"[LOG] Choose scheme {want_code}")
    cards = page.locator("fuse-card")
    chosen = None
    try:
        cards.first.wait_for(state="visible", timeout=15000)
    except TimeoutError:
        print("[FAIL] Scheme cards not visible in time.")
        raise

    count = cards.count()
    print(f"Found {count} scheme cards.")

    for i in range(count):
        txt = (cards.nth(i).inner_text() or "").upper()
        if exact_text in txt and "60D" not in txt:
            chosen = cards.nth(i)
            print(f"[LOG] Found matching card at index {i}")
            break
    if not chosen:
        chosen = page.locator("fuse-card", has_text=exact_text)
        if chosen.count() == 0:
            chosen = page.locator("fuse-card", has_text=want_code)
            if chosen.count() == 0:
                print("[WARN] Desired card not found; using first")
                chosen = cards.first
    chosen.locator("button:has-text('Full Quote')").first.click()
    _pause(800)
    print("[OK]  Scheme selected")

    # -------- uploads --------
    _upload(page, "regCardBack",       row.get("mulkiya_back_path"),     "Reg. Card Back")
    _upload(page, "reg_card_Front",    row.get("mulkiya_front_path"),    "Reg. Card Front")
    _upload(page, "emirated_ID_Front", row.get("emirates_id_path"),      "EID Front")
    _upload(page, "emirated_ID_Back",  row.get("emirates_id_back_path"), "EID Back")
    _upload(page, "driving_Lic_Front", row.get("driving_license_path"),  "DL Front")
    _upload(page, "driving_Lic_Back",  row.get("driving_license_back_path"), "DL Back")

    # -------- Quotation Details (force) --------
    print("[LOG] Quotation Details (force)")
    _panel_select(page, "mat-select[formcontrolname='adtnl_detail_vhclOwnBy']",
                str(row.get("policy_type","INDIVIDUAL")).upper(),
                "Policy Type")
    _panel_select(page, "mat-select[formcontrolname='adtnl_detail_NCD']",
                  str(row.get("ncb","0")), "NCB")
    _panel_select(page, "mat-select[formcontrolname='vhclTPLCoverage']",
                  str(row.get("current_insurance_type","COMPREHENSIVE")).upper(),
                  "Current Insurance Type")

    # -------- Insured details --------
    print("[LOG] Insured details (fill-if-empty)")
    _safe_fill(page, "input[formcontrolname='adtnl_detail_email']", row.get("email",""), "Email")
    _safe_fill(page, "input[formcontrolname='adtnl_detail_mobile']", row.get("insured_mobile",""), "Mobile")
    _safe_fill(page, "input[formcontrolname='e_name']", row.get("insured_name",""), "Insured Name")

    #-------NATIONALITY FIELD---------#
    _searchable_select(page, "mat-select[formcontrolname='e_nationality']",
                       "Find Country ...", row.get("nationality","INDIA"), "Nationality")
    list = page.locator("//mat-option[contains(@class,'mat-active')]/span")
    Counts=list.count()
    print(f"carlistd:{Counts}")

    for i in range(Counts):
        txt = (list.nth(i))
        txt.click()
    #-------NATIONALITY FIELD ENDS---------#

    _safe_fill(page, "input[formcontrolname='e_eid']", row.get("emirates_id",""), "Emirates ID")
    _panel_select(page, "mat-select[formcontrolname='e_gender']", row.get("gender","Male"), "Gender")
    _safe_fill(page, "input[formcontrolname='d_dob']", row.get("dob_driver",""), "DOB")
    _safe_fill(page, "input[formcontrolname='e_expiryDate']", row.get("emirates_id_expiry",""), "EID Expiry")

    lic_val = row.get("license_number","")
    _ensure_license(page, lic_val)
    _panel_select(page, "mat-select[formcontrolname='d_place_issue']",
                  row.get("license_issue_place","Dubai"), "License Issue Place")
    _ensure_license(page, lic_val)
    _safe_fill(page, "input[formcontrolname='d_issue_date']", row.get("license_issue_date",""), "License Issue Date")
    _ensure_license(page, lic_val)
    _safe_fill(page, "input[formcontrolname='d_expiry_date']", row.get("license_expiry_date",""), "License Expiry Date")
    _ensure_license(page, lic_val)

    _safe_fill(page, "input[formcontrolname='d_TC_number']", row.get("tcf_number",""), "TC Number")
    _safe_fill(page, "input[formcontrolname='po_box_number']", row.get("po_box",""), "PO Box")
    _panel_select(page, "mat-select[formcontrolname='po_box_location']",
                  row.get("po_box_location","Dubai"), "PO Box Location")
    _ensure_license(page, lic_val)

    # _searchable_select(page, "mat-select[formcontrolname='driver_occupation']",
    #                    "Find Option ...", row.get("driver_occupation","Banks"), "Driver Occupation")

    #---------------------------------------OCCUPATION FIELD STARTS------------------------------------
    _searchable_select(page, "mat-select[formcontrolname='driver_occupation']",
                       "Find Option ...", row.get("driver_occupation","Banks"), "Driver Occupation")
    list = page.locator("//mat-option[contains(@class,'mat-active')]/span")
    Counts=list.count()
    print(f"carlistd:{Counts}")

    for i in range(Counts):
        txt = (list.nth(i))
        txt.click()
    #---------------------------------------OCCUPATION FIELD ENDS------------------------------------


    _ensure_license(page, lic_val)

    _panel_select(page, "mat-select[formcontrolname='VehicleUsage']",
                  row.get("vehicle_usage","PRIVATE"), "Vehicle Usage")
    _ensure_license(page, lic_val)
    _ensure_license(page, lic_val)

    _safe_fill(page, "input[formcontrolname='rg_chassis_num']", row.get("chassis_no",""), "Chassis Number")
    _ensure_license(page, lic_val)

    page.locator("//div[contains(text(),'Vehicle Details')]").click(); _pause(300)
    _ensure_license(page, lic_val)

    _panel_select(page, "mat-select[formcontrolname='rg_num_passenger']", str(row.get("passenger_count","4")), "Passenger Count")
    _panel_select(page, "mat-select[formcontrolname='transaction_type']", row.get("transaction_type","New Vehicle Registration"), "Transaction Type")
    _panel_select(page, "mat-select[formcontrolname='rg_place_issue']", row.get("registration_issue_place","Dubai"), "Registration Issue Place")
    _searchable_select(page, "mat-select[formcontrolname='rg_type']", "Find Plate Category ...", row.get("registered_type","PRIVATE"), "Registered Type")
    # _panel_select(page, "mat-select[formcontrolname='rg_plateCode']", str(row.get("plate_code","R")), "Plate Code")
    # print("Trying to select Plate Code:", row.get("plate_code","R"))
    
    #------------------plate code panel dropdown-------------------------------------#
    plate_code_selector = page.locator("mat-select[formcontrolname='rg_plateCode']")
    plate_code_selector.scroll_into_view_if_needed()
    plate_code_selector.wait_for(state="visible", timeout=10000)

    # Retry loop to open dropdown
    for i in range(5): # Try up to 5 times
        plate_code_selector.click()
        _pause(500) # Small pause after click
        try:
            page.wait_for_selector("div.cdk-overlay-pane mat-option", state="visible", timeout=5000)
            print(f"[OK] Plate Code dropdown opened after {i+1} attempts.")
            break
        except TimeoutError:
            print(f"[WARN] Plate Code dropdown options not visible after {i+1} attempts. Retrying...")
            if i == 4:
                raise # Re-raise if still not open after max retries

    # Click the option directly
    if not _panel_click_exact_or_first(page, str(row.get("plate_code","R"))):
        print(f"[WARN] Plate Code: exact '{str(row.get("plate_code","R"))}' not found, picked first option")
    else:
        print(f"[OK]  Plate Code -> '{str(row.get("plate_code","R"))}'")
    _pause(150)

    # Wait for the overlay to disappear

    page.locator("div.cdk-overlay-backdrop").wait_for(state="hidden", timeout=10000)

    #-----------------------plate code ends----------------------------------------------#

    _ensure_license(page, lic_val)

    _safe_fill(page, "input[formcontrolname='rg_traffic_plate_num']", row.get("plate_number",""), "Plate Number")
    _safe_fill(page, "input[formcontrolname='rg_TC_num']", row.get("tcf_number",""), "Reg. TC No")
    # set_date_with_js(page, "input[formcontrolname='rg_reg_date']", row.get("first_reg_date", ""), "First Reg Date")
    # --- Set First Registration Date (more stable) ---
    for attempt in range(3):
        set_date_with_js(page, "input[formcontrolname='rg_reg_date']", row.get("first_reg_date", ""), "First Reg Date")
        _pause(800)  # give UI time to process

        try:
            val = page.locator("input[formcontrolname='rg_reg_date']").input_value().strip()
            if val == str(row.get("first_reg_date", "")).strip():
                print(f"[OK] First Reg Date confirmed -> '{val}' (attempt {attempt+1})")
                break
            else:
                print(f"[WARN] First Reg Date disappeared or mismatch (attempt {attempt+1}) — retrying...")
                _pause(1000)
        except Exception as e:
            print(f"[WARN] Could not verify First Reg Date (attempt {attempt+1}): {e}")
            _pause(1000)

    _safe_fill(page, "input[formcontrolname='rg_ins_exp']", row.get("previous_policy_expiry",""), "Prev Ins Exp Date")
    _safe_fill(page, "input[formcontrolname='rg_engin_num']", row.get("engine_number",""), "Engine Number")

    # _searchable_select(page, "mat-select[formcontrolname='vhclColor']",
    #                    "Find Vehicle Color ...", row.get("vehicle_colour","white"), "Vehicle Colour")
    # vehicle_options= page.locator("div.mat-select-panel-wrap mat-option")
    # countss = vehicle_options.count()
    # print(countss)

    # for i in range(countss):
    #     option = vehicle_options.nth(i)
    #     VechileListText = option.inner_text().strip()
    #     print(VechileListText)
        
    #     if VechileListText == row.get("vehicle_colour","white"):
    #         print("clicked white")
    #         option.click()
    #         break

    _searchable_select(page, "mat-select[formcontrolname='vhclColor']",
                    "Find Vehicle Color ...", row.get("vehicle_colour", "white"), "Vehicle Colour")

    vehicle_options = page.locator("div.mat-select-panel-wrap mat-option")
    countss = vehicle_options.count()
    print(countss)

    target_color = row.get("vehicle_colour", "white")
    target_variations = [target_color.lower(), target_color.capitalize(), target_color.upper()]

    for variation in target_variations:
        start_time = time.time()  # Start timer for this variation
        
        for i in range(countss):
            # Check elapsed time, move to next variation if > 2 seconds
            if time.time() - start_time > 1.5:
                print(f"Timeout for variation {variation}")
                break

            option = vehicle_options.nth(i)
            VechileListText = option.inner_text().strip()
            print(VechileListText)

            if VechileListText == variation:
                print("clicked", VechileListText)
                option.click()
                # Exit both loops since selection done
                break
        else:
            # Continue to next variation if inner loop not broken
            continue
        # Break outer loop if inner loop was broken (selection done)
        break


    _click_vehicle_modified(page, row.get("vehicle_modified", "No"))
    _ensure_license(page, lic_val)
    _pause(1200)
    
    # -------- Quote / Update / Email / Print --------
    print("[LOG] Get Quote / Update / Email")
    btn = page.locator("//button/span[text()=' Get Quote ']")
    btn.scroll_into_view_if_needed(); _pause(1200)
    btn.click(); _pause(1500)
    print("[log] clicking the quote.....")
    page.wait_for_load_state("networkidle")

    print("[LOG] Wait for loading text to disappear")
    try:
        page.wait_for_selector("text=Loading", state="hidden", timeout=30000)
        print("[OK] Loading text disappeared.")
    except TimeoutError:
        print("[WARN] Loading text did not disappear within timeout.")

    with page.expect_popup() as pinfo:
        page.locator("//span[contains(text(),'Print Quote')]").click()
    new_page = pinfo.value
    new_page.wait_for_load_state("networkidle")
    dest = os.path.join(artifacts_dir, f"{row.get('record_id','quote')}_dni_quote.pdf")
    if _download_from_print_tab(new_page, dest):
        out['quote_pdf'] = dest
    try:
        print("[LOG] Print Quote + download in new tab")
        new_page.close()
    except Exception as e:
        print(f"[WARN] Error closing new page: {e}")

    # --- Email Payment Link ---
    try:
        page.locator("//span[contains(text(),' Send Pay Link ')]").click()
        _pause(1000) # Give time for the modal to appear

        # Wait for the checkbox to be visible and click it
        checkbox_locator = page.locator("//form[ @class='ng-untouched ng-pristine ng-invalid']//mat-checkbox[ @formcontrolname='termsCondition']//span[ @class='mat-checkbox-inner-container']")
        checkbox_locator.wait_for(state="visible", timeout=10000)
        checkbox_locator.click()
        _pause(500) # Short pause after clicking checkbox

        # Click the "Continue" button
        continue_button_locator = page.locator("//span[text()='Continue']")
        continue_button_locator.click()
        _pause(10000) # Give time for the success modal to appear

        # Check for success message
        page.screenshot(path=os.path.join(artifacts_dir, "before_success_message.png"))
        success_payment_locator = page.locator("div.swal2-html-container")
        if success_payment_locator.count() and success_payment_locator.is_visible():
            success_text = success_payment_locator.inner_text()
            print(f"[OK] Payment link email message: {success_text}")
            #Click the "OK" button on the success modal
            page.locator("//button[text()='OK']").click()
            _pause(500)
        else:
            print("[WARN] Payment link success message not found.")

    except TimeoutError:
        print("[WARN] Timeout while trying to send payment link. Element not found or not visible.")
    except Exception as e:
        print(f"[ERROR] An error occurred while sending payment link: {e}")

    shot_path = os.path.join(artifacts_dir, f"{row.get('record_id','quote')}_{int(time.time())}_DNI_SUCCESS.png")
    try:
        page.screenshot(path=shot_path, full_page=True)
        out["screenshot"] = shot_path
        print(f"[OK]  Success screenshot saved: {shot_path}")
    except Exception as e:
        print(f"[WARN] Could not take success screenshot: {e}")

    return out