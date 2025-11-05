from ..common.normalizers import sval, normalize_mobile_uae, format_eid, as_date

def payload_from_db(row: dict, docs: dict, cfg: dict) -> dict:
    """Map superset lead row to insurer_adamjee expected keys (NO runner logic change)."""
    return {
        # login/base
        "base_url": cfg.get("base_url") or sval(row.get("adamjee_base_url")),
        "username": cfg.get("username"),
        "password": cfg.get("password"),
        # Customer Master
        "customer_type": sval(row.get("policy_type") or "Individual"),
        "first_name": sval(row.get("full_name")),
        "address": sval(row.get("address")),
        "po_box": sval(row.get("po_box")),
        "nationality_code": sval(row.get("nationality_code") or "IND"),
        "dob": as_date(row.get("dob")),
        "email": sval(row.get("email")),
        "mobile": normalize_mobile_uae(row.get("mobile")),
        "city": sval(row.get("city") or "Dubai"),
        "license_no": sval(row.get("license_number")),
        "tcf_no": sval(row.get("tcf_number")),
        "license_issue_date": as_date(row.get("license_issue_date")),
        "license_expiry_date": as_date(row.get("license_expiry_date")),
        "emirates_id": format_eid(row.get("emirates_id")),
        "emirates_id_expiry": as_date(row.get("emirates_id_expiry")),
        # Policy/Vehicle
        "registration_place": sval(row.get("registration_place") or "Dubai"),
        "chassis_no": sval(row.get("chassis_no")),
        "engine_no": sval(row.get("engine_number")),
        "body_color": sval(row.get("vehicle_color") or "BIEGE"),
        "weight_empty": sval(row.get("weight_empty") or "1500"),
        "weight_full": sval(row.get("weight_full") or "3500"),
        "claim_free_years": sval(row.get("claim_free_years") or "0-0"),
        # anything else ignored by runner will be harmless
    }
