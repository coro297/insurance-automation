# apps/router/adapters/alsagr.py
from ..common.normalizers import sval, normalize_mobile_uae, format_eid, as_date

#def payload_from_db(row: dict, docs: dict, cfg: dict) -> dict:
def payload_from_db(row: dict, docs: dict, cfg: dict, artifacts_dir: str) -> dict:
    """
    Build the exact payload expected by insurer_alsagr.py.
    NOTE: We read labels that match the portal UI.
    """
    payload = {
        # PAGE-1
        "insured_type": sval(row.get("insured_type") or "Individual"),     # Individual | Company
        "insured_name": sval(row.get("full_name")),
        "insured_mobile": normalize_mobile_uae(
            row.get("mobile"),
            cfg.get("phone_fix_leading_zero", True),
            cfg.get("phone_local_length", 10)
        ),
        "tcf_number": sval(row.get("tcf_number") or ""),                   # non-empty helps unlock controls

        # policy/usage (native selects exist on ALSAGR)
        # "policy_type": sval(row.get("policy_type") or "Comprehensive"),    # Comprehensive | Third Party
        "insurance_type": sval(row.get("policy_type") or "Comprehensive"),
        "vehicle_usage": sval((row.get("vehicle_usage") or "PRIVATE").upper()),

        "chassis_no": sval(row.get("chassis_no") or ""),
        "region": sval(row.get("region") or ""),                           # optional native select

        # dates (DD/MM/YYYY)
        "dob_driver": as_date(row.get("dob")),
        "first_reg_date": as_date(row.get("first_reg_date")),
        "license_issue_date": as_date(row.get("license_issue_date")),
        "license_expiry_date": as_date(row.get("license_expiry_date")),

        # PAGE-2 (if needed; we’ll try Next first)
        "email": sval(row.get("email") or ""),
        "emirates_id": format_eid(row.get("emirates_id") or ""),
        "gender": sval(row.get("gender") or "Male"),
        "address": sval(row.get("address") or "Dubai"),
        "po_box": sval(row.get("po_box") or ""),

        # dropdowns (labels must match UI)
        "nationality": sval(row.get("nationality") or "India"),
        "emirates_city": sval(row.get("emirates_city") or "Dubai"),
        "transaction_type": sval(row.get("transaction_type") or "New Vehicle Registration"),
        "plate_source": sval(row.get("plate_source") or "Dubai"),
        "plate_code": sval(row.get("plate_code") or "Q"),

        # vehicle (page-2)
        "plate_number": sval(row.get("plate_number") or ""),
        "engine_number": sval(row.get("engine_number") or ""),
        "vehicle_colour": sval(row.get("vehicle_color") or "GRAY"),
        "license_number": sval(row.get("license_number") or ""),
        "vehicle_mileage": sval(row.get("vehicle_mileage") or "15"),
        "previous_policy_type": sval(row.get("previous_policy_type") or "Comprehensive"),
        "previous_policy_expiry": as_date(row.get("previous_policy_expiry")),
        "previous_policy_number": sval(row.get("previous_policy_number") or ""),

        # artifacts + id
        "record_id": sval(row.get("id") or "quote"),
        "artifacts_dir": artifacts_dir,

        # uploads (resolved absolute by router)
        "mulkiya_front": docs.get("mulkiya_front"),
        "mulkiya_back":  docs.get("mulkiya_back"),
        "eid_front":   docs.get("eid_front"),
        "dl_front": docs.get("dl_front"),
    }
    payload["cfg"] = cfg
    return payload
