from ..common.normalizers import sval, normalize_mobile_uae, format_eid, as_date, as_date_hyphen

def payload_from_db(row: dict, docs: dict, cfg: dict) -> dict:
    return {
        "base_url": cfg.get("base_url"),
        "username": cfg.get("username"),
        "password": cfg.get("password"),

        "record_id": sval(row.get("id")),
        "full_name": sval(row.get("full_name")),
        "dob": as_date_hyphen(row.get("dob")) or "30-05-1986",   # runner expects dd-mm-yyyy (kept as-is)
        "gender": sval(row.get("gender") or "Male"),
        "marital_status": sval(row.get("marital_status") or "Married"),
        "mobile": normalize_mobile_uae(row.get("mobile")),
        "email": sval(row.get("email")),
        "source": sval(row.get("source") or "Friend Referral"),

        "emirates_id": format_eid(row.get("emirates_id")),
        "emirates_id_expiry": as_date(row.get("emirates_id_expiry")),
        "tcf_no": sval(row.get("tcf_number")),
        "license_no": sval(row.get("license_number")),
        "license_issue_date": as_date(row.get("license_issue_date")),
        "license_expiry_date": as_date(row.get("license_expiry_date")),

        "insurance_type": sval(row.get("insurance_type") or "Third Party"),
        "claim_free_years": sval(row.get("claim_free_years") or "0"),
        "policy_start_date": as_date(row.get("policy_start_date")),

        # Car Details
        "car_year": sval(row.get("car_year")),
        "car_brand": sval(row.get("car_brand")),
        "car_model": sval(row.get("car_model")),
        "regional_specs": sval(row.get("regional_specs")),
        "trim": sval(row.get("trim")),
        "cylinders": sval(row.get("cylinders")),
        "body_type": sval(row.get("body_type")),
        "passengers": sval(row.get("passengers")),
        "weight": sval(row.get("weight")),
        "use_of_vehicle": sval(row.get("use_of_vehicle")),
        "mortgage_bank": sval(row.get("mortgage_bank")),
        "chassis_no": sval(row.get("chassis_no")),
        "reg_tc_no": sval(row.get("reg_tc_no")),
        "first_reg_date": as_date(row.get("first_reg_date")),
        "reg_expiry_date": as_date(row.get("reg_expiry_date")),
        "reg_emirate": sval(row.get("reg_emirate")),
        "engine_no": sval(row.get("engine_no")),
        "car_color": sval(row.get("car_color")),
        "plate_code": sval(row.get("plate_code")),
        "plate_no": sval(row.get("plate_no")),
        "car_origin": sval(row.get("car_origin")),

        # Current Insurance
        "issuance_type": sval(row.get("issuance_type")),
        "current_insurer": sval(row.get("current_insurer")),
        "current_policy_no": sval(row.get("current_policy_no")),
        "claim_history": sval(row.get("claim_history")),
        "current_ins_expiry": as_date(row.get("current_ins_expiry")),
        "claim_count": sval(row.get("claim_count")),

        "eid_front": docs.get("eid_front"),
        "eid_back":  docs.get("eid_back"),
        "dl_front": docs.get("dl_front"),
        "dl_back":  docs.get("dl_back"),
        "mulkiya_front": docs.get("mulkiya_front"),
        "mulkiya_back":  docs.get("mulkiya_back"),
    }
