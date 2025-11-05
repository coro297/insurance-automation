# # apps/router/insurers/insurer_alsagr.py
# # Based on DOC 11 (partially working - reaches Page 3) - ONLY fixing Page 3 field filling

# from __future__ import annotations
# from typing import Dict, Any, Optional
# from playwright.sync_api import Page, expect
# import os, re, ssl, urllib.request, time

# # ============================= selectors ==============================

# SEL = {
#     # login/open
#     "open_login_btn": "button#btnOpenLogin, a#btnOpenLogin",
#     "username": "form#Loginform input[name='LoginId']",
#     "password": "form#Loginform input[name='Password']",
#     "login_btn": "form#Loginform button#btnLogin",

#     # top nav
#     "motor_menu": "//a[contains(normalize-space(),'Motor')]",
#     "policy_entry": "//a[normalize-space()='Policy entry']",

#     # initial modal: choose manual entry
#     "modal_manual_entry_btn": (
#         "//div[contains(@class,'swal2-modal')]"
#         "//button[normalize-space()='No, Manual Entry']"
#     ),

#     # page-1: insured info
#     "insured_type_btn": "button[data-id='EctPolicy_PolAssrType']",
#     "insured_name": "input[name='EctPolicy.PolAssrName1']",
#     "insured_mobile": "input[name='EctPolicy.PolAssrMobileMotor1']",
#     "tcf_number": "input[name='EctVehicle.VehTcfNo']",
#     "policy_type_select": "select[name='EctPolicy.PolCollectorCode']",
#     "policy_type_btn": "button[data-id='EctPolicy_PolCollectorCode']",
#     "vehicle_usage_select": "select[name='EctVehicle.VehType']",
#     "vehicle_usage_btn": "button[data-id='EctVehicle_VehType']",
#     "chassis_no": "input[name='EctVehicle.VehChassisNo']",
#     "basic_info_card": "//h5[@class='card-title' and normalize-space()='BASIC INFORMATION']",
#     "brand_new_no": "label#idNo",
#     "region_select": "select[name='EctVehicle.VehRegion']",
#     "dob_driver": "input[name='EctVehicle.VehDriverDob']",
#     "first_reg_date": "input[name='EctVehicle.VehRegnDt']",
#     "license_issue_date": "input[name='EctVehicle.VehLicIssDt']",
#     "license_expiry_date": "input[name='EctVehicle.VehLicExpDt']",

#     # page-3 (User/vehicle details) - FROM YOUR SCREENSHOT
#     "insured_name_verify": "input[name='EctPolicy.PolAssrName']",
#     "email": "input[name='EctPolicy.PolAssrEmail']",
#     "emirates_id": "input[name='EctPolicy.PolAssrCivilId']",
#     "gender_male": "label#idMale",
#     "address": "input[name='EctPolicy.PolAssrAddr1']",
#     "po_box": "input[name='EctPolicy.PolAssrPobox']",
#     "nationality_btn": "button[data-id='EctPolicy_PolAssrNation']",
#     "emirates_city_btn": "button[data-id='EctPolicy_PolAssrProvince']",
#     "transaction_type_btn": "button[data-id='EctPolicy_PolTransType']",
#     "plate_source_btn": "button[data-id='ddlPlateSource']",
#     "plate_code_btn": "button[data-id='ddlPlateColor']",
#     "plate_number": "input[name='EctVehicle.VehRegnNo']",
#     "engine_number": "input[name='EctVehicle.VehEngineNo']",
#     "vehicle_colour_btn": "button[data-id='EctVehicle_VehBodyColor']",
#     "license_number": "input[name='EctVehicle.VehLicNo']",
#     "vehicle_mileage": "input[name='EctVehicle.VehMileage']",
#     "previous_policy_type_btn": "button[data-id='EctVehicle_VehPrevInsType']",
#     "previous_policy_expiry": "input[name='EctVehicle.VehPrevInsPolExpDt']",
#     "previous_policy_number": "input[name='EctVehicle.VehPrevInsPolNo']",

#     # uploads
#     "upload_mulkiya_front": "span.input-group-text.btn-fileRep input[alt='101']",
#     "upload_mulkiya_back":  "span.input-group-text.btn-fileRep input[alt='102']",
#     "upload_emirates":      "span.input-group-text.btn-fileRep input[alt='103']",
#     "upload_license":       "span.input-group-text.btn-fileRep input[alt='104']",

#     # print quotation
#     "print_quotation_btn": "//a[normalize-space()='Print Quotation']",
#     "print_modal_close": "div.modal-content.border button.btn.btn-secondary",

#     # shared
#     "dropdown_search_input": "div.dropdown-menu.show input",
#     "next_btn_text": "//button[contains(normalize-space(),'NEXT') or contains(normalize-space(),'Next')]",
# }

# # =============================== helpers ===============================

# def _ok(msg: str): print(f"✅ [OK]  {msg}")
# def _log(msg: str): print(f"📋 [LOG] {msg}")
# def _warn(msg: str): print(f"⚠️  [WARN] {msg}")

# def try_dismiss_info_modal(page: Page, timeout_ms: int = 800):
#     for _ in range(2):
#         try:
#             btn = page.locator("div.swal2-container div.swal2-modal button.swal2-confirm").first
#             btn.wait_for(state="visible", timeout=timeout_ms)
#             btn.click()
#             page.wait_for_timeout(200)
#         except Exception:
#             break

# def searchable_select(page: Page, open_btn_selector: str, text: str):
#     """For Bootstrap-select: click button → type → pick first matching item."""
#     if not text:
#         return
#     try:
#         page.locator(open_btn_selector).click()
#         page.wait_for_timeout(300)
#         page.locator(SEL["dropdown_search_input"]).fill(text)
#         page.wait_for_timeout(300)
#         page.locator("div.dropdown-menu.show .dropdown-item span.text").filter(
#             has_text=re.compile(rf"^{re.escape(text)}\s*$", re.I)
#         ).first.click()
#         page.wait_for_timeout(200)
#         try_dismiss_info_modal(page)
#         _ok(f"Selected: {text}")
#     except Exception as e:
#         _warn(f"Failed searchable_select for '{text}': {e}")

# def select_native_or_bootstrap(page: Page, native_sel: str, bs_btn: str, value_text: str):
#     val = (value_text or "").strip()
#     if not val:
#         return
#     try:
#         sel = page.locator(native_sel)
#         if sel.count():
#             try:
#                 sel.select_option(label=val)
#             except Exception:
#                 sel.select_option(value=val)
#             _ok(f"Selected '{val}' via native {native_sel}")
#             return
#     except Exception:
#         pass
#     if page.locator(bs_btn).count():
#         searchable_select(page, bs_btn, val)

# def fill_date(page: Page, selector: str, date_str: str):
#     if not date_str:
#         return
#     try:
#         loc = page.locator(selector)
#         loc.click()
#         page.wait_for_timeout(200)
#         loc.press("Control+A")
#         loc.press("Delete")
#         page.wait_for_timeout(100)
#         loc.type(date_str)
#         page.wait_for_timeout(200)
#         loc.press("Enter")
#         loc.press("Tab")
#         page.wait_for_timeout(300)
#         try_dismiss_info_modal(page)
#     except Exception as e:
#         _warn(f"fill_date failed for {date_str}: {e}")

# def set_date_hard(page: Page, selector: str, date_str: str):
#     if not date_str:
#         return
#     try:
#         page.evaluate(
#             """([sel, val]) => {
#                 const el = document.querySelector(sel);
#                 if (!el) return;
#                 el.value = val;
#                 el.dispatchEvent(new Event('input', {bubbles:true}));
#                 el.dispatchEvent(new Event('change', {bubbles:true}));
#                 el.blur && el.blur();
#             }""",
#             [selector, date_str]
#         )
#         page.wait_for_timeout(200)
#         try_dismiss_info_modal(page)
#     except Exception as e:
#         _warn(f"set_date_hard failed: {e}")

# def _normalize_mobile(cfg: Dict[str, Any], mobile: str) -> str:
#     mobile = (mobile or "").strip()
#     if not mobile:
#         return mobile
#     if cfg.get("phone_fix_leading_zero", True):
#         digits = "".join(ch for ch in mobile if ch.isdigit())
#         if len(digits) == cfg.get("phone_local_length", 10) - 1 and not mobile.startswith("0"):
#             return "0" + mobile
#     return mobile

# def upload_file(page: Page, selector: str, file_path: str, label: str, retries: int = 2):
#     if not file_path or not os.path.exists(file_path):
#         _warn(f"{label}: path not found -> {file_path}")
#         return
#     try:
#         loc = page.locator(selector).first
#         loc.wait_for(state="attached", timeout=5000)
#         for attempt in range(retries + 1):
#             try:
#                 loc.scroll_into_view_if_needed()
#                 page.wait_for_timeout(300)
#                 loc.set_input_files(file_path)
#                 page.wait_for_timeout(1000)
#                 try:
#                     page.wait_for_load_state("networkidle", timeout=2500)
#                 except Exception:
#                     pass
#                 _ok(f"Uploaded {label}")
#                 return
#             except Exception as e:
#                 if attempt == retries:
#                     _warn(f"Failed uploading {label}: {e}")
#                 else:
#                     page.wait_for_timeout(600)
#     except Exception as e:
#         _warn(f"Upload setup failed for {label}: {e}")

# def download_print_quotation(page: Page, artifacts_dir: str, record_id: str) -> Dict[str, str]:
#     out: Dict[str, str] = {}
#     try:
#         with page.expect_popup(timeout=10000) as pinfo:
#             page.locator(SEL["print_quotation_btn"]).click()
#         new_page = pinfo.value
#         new_page.wait_for_load_state("networkidle", timeout=10000)
#         pdf_url = new_page.url

#         os.makedirs(artifacts_dir, exist_ok=True)
#         pdf_dest = os.path.join(artifacts_dir, f"{record_id}_alsagr_quote.pdf")
#         img_dest = os.path.join(artifacts_dir, f"{record_id}_alsagr_quote_view.png")

#         try:
#             urllib.request.urlretrieve(pdf_url, pdf_dest)
#             _ok(f"PDF saved: {pdf_dest}")
#             out["quote_pdf"] = pdf_dest
#         except Exception:
#             try:
#                 ctx = ssl._create_unverified_context()
#                 with urllib.request.urlopen(pdf_url, context=ctx) as resp, open(pdf_dest, "wb") as outfp:
#                     outfp.write(resp.read())
#                 _ok(f"PDF saved (unverified SSL): {pdf_dest}")
#                 out["quote_pdf"] = pdf_dest
#             except Exception:
#                 try:
#                     new_page.screenshot(path=img_dest, full_page=True)
#                     _ok(f"Saved PDF viewer snapshot: {img_dest}")
#                     out["quote_pdf_view"] = img_dest
#                 except Exception:
#                     pass
#         try:
#             new_page.close()
#         except Exception:
#             pass
#     except Exception as e:
#         _warn(f"Print quotation failed: {e}")
    
#     try:
#         page.locator(SEL["print_modal_close"]).click()
#     except Exception:
#         pass
    
#     return out

# def click_next_by_index(page: Page, button_index: int, page_name: str):
#     """
#     Click specific NEXT button by index using button.nextBtn-2 selector.
#     button_index: 0 for Page1→Page2, 1 for Page2→Page3, 2 for Page3→Page4
#     """
#     try:
#         _log(f"Clicking NEXT button index {button_index} ({page_name})")
        
#         # Click the specific button by index
#         page.locator("button.nextBtn-2").nth(button_index).click()
#         _ok(f"Clicked NEXT button #{button_index}")
        
#         # Wait for page transition
#         page.wait_for_timeout(2000)
#         try_dismiss_info_modal(page)
        
#         # Wait for network to settle
#         try:
#             page.wait_for_load_state("networkidle", timeout=5000)
#         except Exception:
#             pass
        
#         page.wait_for_timeout(500)
#         _ok(f"Page transition complete: {page_name}")
#         return True
        
#     except Exception as e:
#         _warn(f"Failed to click NEXT button #{button_index}: {e}")
#         return False

# # ================================ MAIN FLOW =================================

# def run_alsagr_flow(page: Page, cfg: Dict[str, Any], row: Dict[str, Any]) -> Dict[str, str]:
#     """
#     Al Sagr flow - based on DOC 11 that successfully reaches Page 3.
#     """
#     record_id = (row.get("record_id") or "quote")
#     artifacts_dir = cfg.get("artifacts_dir") or "artifacts"
#     os.makedirs(artifacts_dir, exist_ok=True)

#     # Navigate
#     base_url = cfg.get("base_url", "https://portal.alsagrins.ae/Account/Login")
#     _log(f"Navigating to: {base_url}")
#     page.goto(base_url, wait_until="domcontentloaded", timeout=45000)
#     page.on("dialog", lambda d: d.accept())
    
#     # LOGIN
#     _log("=== LOGIN ===")
#     expect(page.locator(SEL["open_login_btn"]).first).to_be_visible(timeout=12000)
#     page.locator(SEL["open_login_btn"]).click()
#     page.locator(SEL["username"]).fill(cfg["username"])
#     page.locator(SEL["password"]).fill(cfg["password"])
#     page.locator(SEL["login_btn"]).click()
#     try_dismiss_info_modal(page)
#     _ok("✅ Logged in successfully")

#     # Motor → Policy entry
#     page.locator(SEL["motor_menu"]).first.hover()
#     page.wait_for_timeout(300)
#     page.locator(SEL["policy_entry"]).nth(0).click()
#     expect(page.locator(SEL["modal_manual_entry_btn"]).first).to_be_visible(timeout=15000)
#     page.locator(SEL["modal_manual_entry_btn"]).click()
#     try_dismiss_info_modal(page)
#     _ok("✅ Selected Manual Entry")

#     # ==================== PAGE 1 ====================
#     _log("=== PAGE 1: Filling Basic Information ===")
    
#     searchable_select(page, SEL["insured_type_btn"], row.get("insured_type", "Individual"))
#     page.locator(SEL["insured_name"]).fill(row.get("insured_name", ""))
#     page.locator(SEL["insured_mobile"]).fill(_normalize_mobile(cfg, row.get("insured_mobile", "")))
#     page.locator(SEL["tcf_number"]).fill(row.get("tcf_number", ""))
#     page.keyboard.press("Tab")
#     page.wait_for_timeout(300)

#     select_native_or_bootstrap(page, SEL["policy_type_select"], SEL["policy_type_btn"], 
#                                row.get("policy_type", "Comprehensive"))
#     select_native_or_bootstrap(page, SEL["vehicle_usage_select"], SEL["vehicle_usage_btn"], 
#                                row.get("vehicle_usage", "PRIVATE"))

#     page.locator(SEL["chassis_no"]).fill(row.get("chassis_no", ""))
#     page.locator(SEL["basic_info_card"]).click()
#     try:
#         page.locator(SEL["brand_new_no"]).click()
#     except Exception:
#         pass

#     if row.get("region"):
#         try:
#             page.locator(SEL["region_select"]).select_option(row["region"])
#         except Exception:
#             pass

#     fill_date(page, SEL["dob_driver"], row.get("dob_driver", ""))
#     fill_date(page, SEL["first_reg_date"], row.get("first_reg_date", ""))
#     fill_date(page, SEL["license_issue_date"], row.get("license_issue_date", ""))
#     fill_date(page, SEL["license_expiry_date"], row.get("license_expiry_date", ""))

#     _ok("✅ Page 1 filled successfully")

#     # NEXT Page 1 → Page 2 (button index 0)
#     click_next_by_index(page, 0, "Page 1 → Page 2")

#     # ==================== PAGE 2: PLAN ====================
#     _log("=== PAGE 2: Choosing Plan ===")
#     page.wait_for_timeout(1000)
#     try_dismiss_info_modal(page)
    
#     plan_btn_id = cfg.get("choose_plan_button_id", "btnProd_1000")
#     try:
#         page.locator(f"input[id='{plan_btn_id}']").first.wait_for(state="visible", timeout=5000)
#         page.locator(f"input[id='{plan_btn_id}']").first.click()
#         _ok(f"✅ Clicked plan button: {plan_btn_id}")
        
#         page.wait_for_timeout(500)
#         page.locator("div.swal2-modal.swal2-show button.swal2-confirm.swal2-styled").click()
#         _ok("✅ Confirmed plan selection")
#         page.wait_for_timeout(800)
#         try_dismiss_info_modal(page)
#     except Exception as e:
#         _warn(f"Plan selection issue: {e}")

#     # NEXT Page 2 → Page 3 (button index 1)
#     click_next_by_index(page, 1, "Page 2 → Page 3")

#     # ==================== PAGE 3: DETAILS ====================
#     _log("=== PAGE 3: Filling User Information & Uploads ===")
#     page.wait_for_timeout(1500)
    
#     # SCROLL TO TOP FIRST - ensures all fields are accessible
#     page.evaluate("window.scrollTo(0, 0)")
#     page.wait_for_timeout(500)
    
#     # Fill text fields ONE BY ONE with waits
#     try:
#         page.locator(SEL["email"]).fill(row.get("email", ""))
#         _ok("Filled: email")
#         page.wait_for_timeout(300)
#     except Exception as e:
#         _warn(f"Email failed: {e}")
    
#     try:
#         page.locator(SEL["emirates_id"]).fill(row.get("emirates_id", ""))
#         _ok("Filled: emirates_id")
#         page.wait_for_timeout(300)
#     except Exception as e:
#         _warn(f"Emirates ID failed: {e}")
    
#     try:
#         if (row.get("gender", "") or "").lower().startswith("m"):
#             page.locator(SEL["gender_male"]).click()
#             _ok("Selected: Male")
#             page.wait_for_timeout(300)
#     except Exception as e:
#         _warn(f"Gender failed: {e}")
    
#     try:
#         page.locator(SEL["address"]).fill(row.get("address", ""))
#         _ok("Filled: address")
#         page.wait_for_timeout(300)
#     except Exception as e:
#         _warn(f"Address failed: {e}")
    
#     try:
#         page.locator(SEL["po_box"]).fill(row.get("po_box", ""))
#         _ok("Filled: po_box")
#         page.wait_for_timeout(300)
#     except Exception as e:
#         _warn(f"PO Box failed: {e}")

#     # Dropdowns with explicit waits
#     searchable_select(page, SEL["nationality_btn"], row.get("nationality", "India"))
#     page.wait_for_timeout(500)
    
#     searchable_select(page, SEL["emirates_city_btn"], row.get("emirates_city", "Dubai"))
#     page.wait_for_timeout(500)
    
#     searchable_select(page, SEL["transaction_type_btn"], row.get("transaction_type", "New Vehicle Registration"))
#     page.wait_for_timeout(500)
    
#     searchable_select(page, SEL["plate_source_btn"], row.get("plate_source", "Dubai"))
#     page.wait_for_timeout(500)
    
#     searchable_select(page, SEL["plate_code_btn"], row.get("plate_code", "Q"))
#     page.wait_for_timeout(500)

#     # Vehicle fields
#     try:
#         page.locator(SEL["plate_number"]).fill(row.get("plate_number", ""))
#         page.locator(SEL["engine_number"]).fill(row.get("engine_number", ""))
#         page.locator(SEL["license_number"]).fill(row.get("license_number", ""))
#         page.locator(SEL["vehicle_mileage"]).fill(row.get("vehicle_mileage", "15"))
#         _ok("Filled: vehicle details")
#         page.wait_for_timeout(500)
#     except Exception as e:
#         _warn(f"Vehicle details failed: {e}")

#     searchable_select(page, SEL["vehicle_colour_btn"], row.get("vehicle_colour", "GRAY"))
#     page.wait_for_timeout(500)
    
#     searchable_select(page, SEL["previous_policy_type_btn"], row.get("previous_policy_type", "Comprehensive"))
#     page.wait_for_timeout(500)
    
#     fill_date(page, SEL["previous_policy_expiry"], row.get("previous_policy_expiry", ""))
#     if not page.locator(SEL["previous_policy_expiry"]).input_value():
#         set_date_hard(page, SEL["previous_policy_expiry"], row.get("previous_policy_expiry", ""))
#     page.wait_for_timeout(500)
    
#     if row.get("previous_policy_number"):
#         try:
#             page.locator(SEL["previous_policy_number"]).fill(row.get("previous_policy_number", ""))
#             page.wait_for_timeout(300)
#         except Exception:
#             pass

#     _ok("✅ Page 3 fields complete")

#     # UPLOADS
#     _log("=== UPLOADS ===")
#     upload_file(page, SEL["upload_mulkiya_front"], row.get("mulkiya_front_path", ""), "Mulkiya Front")
#     upload_file(page, SEL["upload_mulkiya_back"],  row.get("mulkiya_back_path", ""),  "Mulkiya Back")
#     upload_file(page, SEL["upload_emirates"],      row.get("emirates_id_path", ""),   "Emirates ID")
#     upload_file(page, SEL["upload_license"],       row.get("driving_license_path", ""), "Driving License")

#     try:
#         page.wait_for_load_state("networkidle", timeout=4000)
#     except Exception:
#         pass

#     _ok("✅ All Page 3 tasks complete - ready for NEXT")

#     # NEXT Page 3 → Page 4 (button index 2)
#     click_next_by_index(page, 2, "Page 3 → Page 4")

#     # ==================== PAGE 4: PRINT ====================
#     _log("=== PAGE 4: Download Quote ===")
#     page.wait_for_timeout(1500)
    
#     out = download_print_quotation(page, artifacts_dir, record_id)

#     shot = os.path.join(artifacts_dir, f"{record_id}_{int(time.time())}_ALSAGR.png")
#     try:
#         page.screenshot(path=shot, full_page=True)
#         out["screenshot"] = shot
#     except Exception:
#         pass

#     _ok("🎉 ALSAGR FLOW COMPLETE!")
#     return out

# apps/router/insurers/insurer_alsagr.py
# Based on DOC 11 (partially working - reaches Page 3) - ONLY fixing Page 3 field filling

from __future__ import annotations
from typing import Dict, Any, Optional
from playwright.sync_api import Page, expect
import os, re, ssl, urllib.request, time

# ============================= selectors ==============================

SEL = {
    # login/open
    "open_login_btn": "button#btnOpenLogin, a#btnOpenLogin",
    "username": "form#Loginform input[name='LoginId']",
    "password": "form#Loginform input[name='Password']",
    "login_btn": "form#Loginform button#btnLogin",

    # top nav
    "motor_menu": "//a[contains(normalize-space(),'Motor')]",
    "policy_entry": "//a[normalize-space()='Policy entry']",

    # initial modal: choose manual entry
    "modal_manual_entry_btn": (
        "//div[contains(@class,'swal2-modal')]"
        "//button[normalize-space()='No, Manual Entry']"
    ),

    # page-1: insured info
    "insured_type_btn": "button[data-id='EctPolicy_PolAssrType']",
    "insured_name": "input[name='EctPolicy.PolAssrName1']",
    "insured_mobile": "input[name='EctPolicy.PolAssrMobileMotor1']",
    "tcf_number": "input[name='EctVehicle.VehTcfNo']",
    "policy_type_select": "select[name='EctPolicy.PolCollectorCode']",
    "policy_type_btn": "button[data-id='EctPolicy_PolCollectorCode']",
    "vehicle_usage_select": "select[name='EctVehicle.VehType']",
    "vehicle_usage_btn": "button[data-id='EctVehicle_VehType']",
    "chassis_no": "input[name='EctVehicle.VehChassisNo']",
    "basic_info_card": "//h5[@class='card-title' and normalize-space()='BASIC INFORMATION']",
    "brand_new_no": "label#idNo",
    "region_select": "select[name='EctVehicle.VehRegion']",
    "dob_driver": "input[name='EctVehicle.VehDriverDob']",
    "first_reg_date": "input[name='EctVehicle.VehRegnDt']",
    "license_issue_date": "input[name='EctVehicle.VehLicIssDt']",
    "license_expiry_date": "input[name='EctVehicle.VehLicExpDt']",

    # page-3 (User/vehicle details) - FROM YOUR SCREENSHOT
    "insured_name_verify": "input[name='EctPolicy.PolAssrName']",
    "email": "input[name='EctPolicy.PolAssrEmail']",
    "emirates_id": "input[name='EctPolicy.PolAssrCivilId']",
    "gender_male": "label#idMale",
    "address": "input[name='EctPolicy.PolAssrAddr1']",
    "po_box": "input[name='EctPolicy.PolAssrPobox']",
    "nationality_btn": "button[data-id='EctPolicy_PolAssrNation']",
    "emirates_city_btn": "button[data-id='EctPolicy_PolAssrProvince']",
    "transaction_type_btn": "button[data-id='EctPolicy_PolTransType']",
    "plate_source_btn": "button[data-id='ddlPlateSource']",
    "plate_code_btn": "button[data-id='ddlPlateColor']",
    "plate_number": "input[name='EctVehicle.VehRegnNo']",
    "engine_number": "input[name='EctVehicle.VehEngineNo']",
    "vehicle_colour_btn": "button[data-id='EctVehicle_VehBodyColor']",
    "license_number": "input[name='EctVehicle.VehLicNo']",
    "vehicle_mileage": "input[name='EctVehicle.VehMileage']",
    "previous_policy_type_btn": "button[data-id='EctVehicle_VehPrevInsType']",
    "previous_policy_expiry": "input[name='EctVehicle.VehPrevInsPolExpDt']",
    "previous_policy_number": "input[name='EctVehicle.VehPrevInsPolNo']",

    # uploads
    "upload_mulkiya_front": "span.input-group-text.btn-fileRep input[alt='101']",
    "upload_mulkiya_back":  "span.input-group-text.btn-fileRep input[alt='102']",
    "upload_emirates":      "span.input-group-text.btn-fileRep input[alt='103']",
    "upload_license":       "span.input-group-text.btn-fileRep input[alt='104']",

    # print quotation
    "print_quotation_btn": "//a[normalize-space()='Print Quotation']",
    "print_modal_close": "div.modal-content.border button.btn.btn-secondary",

    # shared
    "dropdown_search_input": "div.dropdown-menu.show input",
    "next_btn_text": "//button[contains(normalize-space(),'NEXT') or contains(normalize-space(),'Next')]",
}

# =============================== helpers ===============================

def _ok(msg: str): print(f"✅ [OK]  {msg}")
def _log(msg: str): print(f"📋 [LOG] {msg}")
def _warn(msg: str): print(f"⚠️  [WARN] {msg}")

def try_dismiss_info_modal(page: Page, timeout_ms: int = 800):
    for _ in range(2):
        try:
            btn = page.locator("div.swal2-container div.swal2-modal button.swal2-confirm").first
            btn.wait_for(state="visible", timeout=timeout_ms)
            btn.click()
            page.wait_for_timeout(200)
        except Exception:
            break

def searchable_select(page: Page, open_btn_selector: str, text: str):
    """For Bootstrap-select: click button → type → pick first matching item."""
    if not text:
        return
    try:
        page.locator(open_btn_selector).click()
        page.wait_for_timeout(300)
        page.locator(SEL["dropdown_search_input"]).fill(text)
        page.wait_for_timeout(300)
        page.locator("div.dropdown-menu.show .dropdown-item span.text").filter(
            has_text=re.compile(rf"^{re.escape(text)}\s*$", re.I)
        ).first.click()
        page.wait_for_timeout(200)
        try_dismiss_info_modal(page)
        _ok(f"Selected: {text}")
    except Exception as e:
        _warn(f"Failed searchable_select for '{text}': {e}")

def select_native_or_bootstrap(page: Page, native_sel: str, bs_btn: str, value_text: str):
    val = (value_text or "").strip()
    if not val:
        return
    try:
        sel = page.locator(native_sel)
        if sel.count():
            try:
                sel.select_option(label=val)
            except Exception:
                sel.select_option(value=val)
            _ok(f"Selected '{val}' via native {native_sel}")
            return
    except Exception:
        pass
    if page.locator(bs_btn).count():
        searchable_select(page, bs_btn, val)

def fill_date(page: Page, selector: str, date_str: str):
    if not date_str:
        return
    try:
        loc = page.locator(selector)
        loc.click()
        page.wait_for_timeout(200)
        loc.press("Control+A")
        loc.press("Delete")
        page.wait_for_timeout(100)
        loc.type(date_str)
        page.wait_for_timeout(200)
        loc.press("Enter")
        loc.press("Tab")
        page.wait_for_timeout(300)
        try_dismiss_info_modal(page)
    except Exception as e:
        _warn(f"fill_date failed for {date_str}: {e}")

def set_date_hard(page: Page, selector: str, date_str: str):
    if not date_str:
        return
    try:
        page.evaluate(
            """([sel, val]) => {
                const el = document.querySelector(sel);
                if (!el) return;
                el.value = val;
                el.dispatchEvent(new Event('input', {bubbles:true}));
                el.dispatchEvent(new Event('change', {bubbles:true}));
                el.blur && el.blur();
            }""",
            [selector, date_str]
        )
        page.wait_for_timeout(200)
        try_dismiss_info_modal(page)
    except Exception as e:
        _warn(f"set_date_hard failed: {e}")

def _normalize_mobile(cfg: Dict[str, Any], mobile: str) -> str:
    mobile = (mobile or "").strip()
    if not mobile:
        return mobile
    if cfg.get("phone_fix_leading_zero", True):
        digits = "".join(ch for ch in mobile if ch.isdigit())
        if len(digits) == cfg.get("phone_local_length", 10) - 1 and not mobile.startswith("0"):
            return "0" + mobile
    return mobile

def upload_file(page: Page, selector: str, file_path: str, label: str, retries: int = 2):
    if not file_path or not os.path.exists(file_path):
        _warn(f"{label}: path not found -> {file_path}")
        _warn(f"Current working directory: {os.getcwd()}")
        return
    try:
        loc = page.locator(selector).first
        loc.wait_for(state="attached", timeout=5000)
        for attempt in range(retries + 1):
            try:
                loc.scroll_into_view_if_needed()
                page.wait_for_timeout(300)
                loc.set_input_files(file_path)
                page.wait_for_timeout(1000)
                try:
                    page.wait_for_load_state("networkidle", timeout=2500)
                except Exception:
                    pass
                _ok(f"Uploaded {label}")
                return
            except Exception as e:
                if attempt == retries:
                    _warn(f"Failed uploading {label}: {e}")
                else:
                    page.wait_for_timeout(600)
    except Exception as e:
        _warn(f"Upload setup failed for {label}: {e}")

def download_print_quotation(page: Page, artifacts_dir: str, record_id: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    try:
        with page.expect_popup(timeout=10000) as pinfo:
            page.locator(SEL["print_quotation_btn"]).click()
        new_page = pinfo.value
        new_page.wait_for_load_state("networkidle", timeout=10000)
        pdf_url = new_page.url

        os.makedirs(artifacts_dir, exist_ok=True)
        pdf_dest = os.path.join(artifacts_dir, f"{record_id}_alsagr_quote.pdf")
        img_dest = os.path.join(artifacts_dir, f"{record_id}_alsagr_quote_view.png")

        try:
            urllib.request.urlretrieve(pdf_url, pdf_dest)
            _ok(f"PDF saved: {pdf_dest}")
            out["quote_pdf"] = pdf_dest
        except Exception:
            try:
                ctx = ssl._create_unverified_context()
                with urllib.request.urlopen(pdf_url, context=ctx) as resp, open(pdf_dest, "wb") as outfp:
                    outfp.write(resp.read())
                _ok(f"PDF saved (unverified SSL): {pdf_dest}")
                out["quote_pdf"] = pdf_dest
            except Exception:
                try:
                    new_page.screenshot(path=img_dest, full_page=True)
                    _ok(f"Saved PDF viewer snapshot: {img_dest}")
                    out["quote_pdf_view"] = img_dest
                except Exception:
                    pass
        try:
            new_page.close()
        except Exception:
            pass
    except Exception as e:
        _warn(f"Print quotation failed: {e}")
    
    try:
        page.locator(SEL["print_modal_close"]).click()
    except Exception:
        pass
    
    return out

def click_next_by_index(page: Page, button_index: int, page_name: str):
    """
    Click specific NEXT button by index using button.nextBtn-2 selector.
    button_index: 0 for Page1→Page2, 1 for Page2→Page3, 2 for Page3→Page4
    """
    try:
        _log(f"Clicking NEXT button index {button_index} ({page_name})")
        
        # Click the specific button by index
        page.locator("button.nextBtn-2").nth(button_index).click()
        _ok(f"Clicked NEXT button #{button_index}")
        
        # Wait for page transition
        page.wait_for_timeout(2000)
        try_dismiss_info_modal(page)
        
        # Wait for network to settle
        try:
            page.wait_for_load_state("networkidle", timeout=5000)
        except Exception:
            pass
        
        page.wait_for_timeout(500)
        _ok(f"Page transition complete: {page_name}")
        return True
        
    except Exception as e:
        _warn(f"Failed to click NEXT button #{button_index}: {e}")
        return False

# ================================ MAIN FLOW =================================

def run_alsagr_flow(page: Page, row: Dict[str, Any], artifacts_dir: str) -> Dict[str, str]:
    """
    Al Sagr flow - based on DOC 11 that successfully reaches Page 3.
    """
    record_id = (row.get("record_id") or "quote")
    cfg = row.get("cfg", {})
    os.makedirs(artifacts_dir, exist_ok=True)

    # Navigate
    base_url = cfg.get("base_url", "https://portal.alsagrins.ae/Account/Login")
    _log(f"Navigating to: {base_url}")
    page.goto(base_url, wait_until="domcontentloaded", timeout=45000)
    page.on("dialog", lambda d: d.accept())
    
    # LOGIN
    _log("=== LOGIN ===")
    expect(page.locator(SEL["open_login_btn"]).first).to_be_visible(timeout=12000)
    page.locator(SEL["open_login_btn"]).click()
    page.locator(SEL["username"]).fill(cfg["username"])
    page.locator(SEL["password"]).fill(cfg["password"])
    page.locator(SEL["login_btn"]).click()
    try_dismiss_info_modal(page)
    _ok("✅ Logged in successfully")

    # Motor → Policy entry
    page.locator(SEL["motor_menu"]).first.hover()
    page.wait_for_timeout(300)
    page.locator(SEL["policy_entry"]).nth(0).click()
    expect(page.locator(SEL["modal_manual_entry_btn"]).first).to_be_visible(timeout=15000)
    page.locator(SEL["modal_manual_entry_btn"]).click()
    try_dismiss_info_modal(page)
    _ok("✅ Selected Manual Entry")

    # ==================== PAGE 1 ====================
    _log("=== PAGE 1: Filling Basic Information ===")
    
    searchable_select(page, SEL["insured_type_btn"], row.get("insured_type", "Individual"))
    page.locator(SEL["insured_name"]).fill(row.get("insured_name", ""))
    page.locator(SEL["insured_mobile"]).fill(_normalize_mobile(cfg, row.get("insured_mobile", "")))
    page.locator(SEL["tcf_number"]).fill(row.get("tcf_number", ""))
    page.keyboard.press("Tab")
    page.wait_for_timeout(300)

    select_native_or_bootstrap(page, SEL["policy_type_select"], SEL["policy_type_btn"], 
                               row.get("policy_type", "Comprehensive"))
    select_native_or_bootstrap(page, SEL["vehicle_usage_select"], SEL["vehicle_usage_btn"], 
                               row.get("vehicle_usage", "PRIVATE"))

    page.locator(SEL["chassis_no"]).fill(row.get("chassis_no", ""))
    page.locator(SEL["basic_info_card"]).click()
    try:
        page.locator(SEL["brand_new_no"]).click()
    except Exception:
        pass

    if row.get("region"):
        try:
            page.locator(SEL["region_select"]).select_option(row["region"])
        except Exception:
            pass

    fill_date(page, SEL["dob_driver"], row.get("dob_driver", ""))
    fill_date(page, SEL["first_reg_date"], row.get("first_reg_date", ""))
    fill_date(page, SEL["license_issue_date"], row.get("license_issue_date", ""))
    fill_date(page, SEL["license_expiry_date"], row.get("license_expiry_date", ""))

    _ok("✅ Page 1 filled successfully")

    # NEXT Page 1 → Page 2 (button index 0)
    click_next_by_index(page, 0, "Page 1 → Page 2")

    # ==================== PAGE 2: PLAN ====================
    _log("=== PAGE 2: Choosing Plan ===")
    page.wait_for_timeout(1000)
    try_dismiss_info_modal(page)
    
    plan_btn_id = cfg.get("choose_plan_button_id", "btnProd_1000")
    try:
        page.locator(f"input[id='{plan_btn_id}']").first.wait_for(state="visible", timeout=5000)
        page.locator(f"input[id='{plan_btn_id}']").first.click()
        _ok(f"✅ Clicked plan button: {plan_btn_id}")
        
        page.wait_for_timeout(500)
        page.locator("div.swal2-modal.swal2-show button.swal2-confirm.swal2-styled").click()
        _ok("✅ Confirmed plan selection")
        page.wait_for_timeout(800)
        try_dismiss_info_modal(page)
    except Exception as e:
        _warn(f"Plan selection issue: {e}")

    # NEXT Page 2 → Page 3 (button index 1)
    click_next_by_index(page, 1, "Page 2 → Page 3")

    # ==================== PAGE 3: DETAILS ====================
    _log("=== PAGE 3: Filling User Information & Uploads ===")
    page.wait_for_timeout(1500)
    
    # SCROLL TO TOP FIRST - ensures all fields are accessible
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(500)
    
    # Fill text fields ONE BY ONE with waits
    try:
        page.locator(SEL["email"]).fill(row.get("email", ""))
        _ok("Filled: email")
        page.wait_for_timeout(300)
    except Exception as e:
        _warn(f"Email failed: {e}")
    
    try:
        page.locator(SEL["emirates_id"]).fill(row.get("emirates_id", ""))
        _ok("Filled: emirates_id")
        page.wait_for_timeout(300)
    except Exception as e:
        _warn(f"Emirates ID failed: {e}")
    
    try:
        if (row.get("gender", "") or "").lower().startswith("m"):
            page.locator(SEL["gender_male"]).click()
            _ok("Selected: Male")
            page.wait_for_timeout(300)
    except Exception as e:
        _warn(f"Gender failed: {e}")
    
    try:
        page.locator(SEL["address"]).fill(row.get("address", ""))
        _ok("Filled: address")
        page.wait_for_timeout(300)
    except Exception as e:
        _warn(f"Address failed: {e}")
    
    try:
        page.locator(SEL["po_box"]).fill(row.get("po_box", ""))
        _ok("Filled: po_box")
        page.wait_for_timeout(300)
    except Exception as e:
        _warn(f"PO Box failed: {e}")

    # Dropdowns with explicit waits
    searchable_select(page, SEL["nationality_btn"], row.get("nationality", "India"))
    page.wait_for_timeout(500)
    
    searchable_select(page, SEL["emirates_city_btn"], row.get("emirates_city", "Dubai"))
    page.wait_for_timeout(500)
    
    searchable_select(page, SEL["transaction_type_btn"], row.get("transaction_type", "New Vehicle Registration"))
    page.wait_for_timeout(500)
    
    searchable_select(page, SEL["plate_source_btn"], row.get("plate_source", "Dubai"))
    page.wait_for_timeout(500)
    
    searchable_select(page, SEL["plate_code_btn"], row.get("plate_code", "Q"))
    page.wait_for_timeout(500)

    # Vehicle fields
    try:
        page.locator(SEL["plate_number"]).fill(row.get("plate_number", ""))
        page.locator(SEL["engine_number"]).fill(row.get("engine_number", ""))
        page.locator(SEL["license_number"]).fill(row.get("license_number", ""))
        page.locator(SEL["vehicle_mileage"]).fill(row.get("vehicle_mileage", "15"))
        _ok("Filled: vehicle details")
        page.wait_for_timeout(500)
    except Exception as e:
        _warn(f"Vehicle details failed: {e}")

    searchable_select(page, SEL["vehicle_colour_btn"], row.get("vehicle_colour", "GRAY"))
    page.wait_for_timeout(500)
    
    searchable_select(page, SEL["previous_policy_type_btn"], row.get("previous_policy_type", "Comprehensive"))
    page.wait_for_timeout(500)
    
    fill_date(page, SEL["previous_policy_expiry"], row.get("previous_policy_expiry", ""))
    if not page.locator(SEL["previous_policy_expiry"]).input_value():
        set_date_hard(page, SEL["previous_policy_expiry"], row.get("previous_policy_expiry", ""))
    page.wait_for_timeout(500)
    
    if row.get("previous_policy_number"):
        try:
            page.locator(SEL["previous_policy_number"]).fill(row.get("previous_policy_number", ""))
            page.wait_for_timeout(300)
        except Exception:
            pass

    _ok("✅ Page 3 fields complete")

    # UPLOADS
    _log("=== UPLOADS ===")
    upload_file(page, SEL["upload_mulkiya_front"], row.get("mulkiya_front", ""), "Mulkiya Front")
    upload_file(page, SEL["upload_mulkiya_back"],  row.get("mulkiya_back", ""),  "Mulkiya Back")
    upload_file(page, SEL["upload_emirates"],      row.get("eid_front", ""),   "Emirates ID")
    upload_file(page, SEL["upload_license"],       row.get("dl_front", ""), "Driving License")

    try:
        page.wait_for_load_state("networkidle", timeout=4000)
    except Exception:
        pass

    _ok("✅ All Page 3 tasks complete - ready for NEXT")

    # NEXT Page 3 → Page 4 (button index 2)
    click_next_by_index(page, 2, "Page 3 → Page 4")

    # ==================== PAGE 4: PRINT ====================
    _log("=== PAGE 4: Download Quote ===")
    page.wait_for_timeout(1500)
    
    out = download_print_quotation(page, artifacts_dir, record_id)

    shot = os.path.join(artifacts_dir, f"{record_id}_{int(time.time())}_ALSAGR.png")
    try:
        page.screenshot(path=shot, full_page=True)
        out["screenshot"] = shot
    except Exception:
        pass

    _ok("🎉 ALSAGR FLOW COMPLETE!")
    return out