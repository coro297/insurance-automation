
from ..common.normalizers import sval, normalize_mobile_uae, format_eid, as_date

# ✅ Valid occupation dropdown values from DNI
valid_occupations = {
    "(Onshore) Mining/Quarrying/Oil Extraction",
    "Agriculture , Hunting , Forestry and Fishing",
    "Arts. Crafts , Design , Literary",
    "Asbestos Industry",
    "Aviation",
    "Banks",
    "Cement Factory or Industry",
    "Coal Mining Industry",
    "Conglomerate",
    "Construction and Building",
    "Diplomatic Agency",
    "Domestic Workers / Janitor/ Cleaning Services",
    "Education/Academia",
    "Electricity , Gas and Water Supply",
    "Entertainment and Media",
    "Foundries - Factory that Produces Metal Castings",
    "Government and Public Administration",
    "Health and Social Work",
    "Heavy Manufacturing/ Heavy Industrial / Other Heavy Blue Collar",
    "Hotels , Restaurant, Tourism and Hospitality",
    "Industry Dealing with Silica",
    "Light Manufacturing/ Light Industrial / Other Light Blue Collar",
    "Military, Defense and Police",
    "NGOs /Extraterritorial Organizations and Bodies",
    "Nursery Aides",
    "Offshore Risks",
    "Other Financials/Business , IT and  Admin/Consultants/White collar (Office based)",
    "Other Mixed Light and Heavy Blue Collar",
    "Other Mixed White and Light Blue Collar",
    "Perfume Manufacturing Industry",
    "Port and Dock Services / Underwriter Activities",
    "Real Estate/Property Management/Shopping Malls /Urban Development",
    "Retail/Trade",
    "Security Services (Without Dealing in Arms  and  Ammunition)",
    "Sports and Recreation",
    "Stone Mining Industry",
    "Tractors/Trailer/Heavy Truck Drivers",
    "Transport, Storage and Logistics",
}

DEFAULT_OCCUPATION = "Banks"  # ✅ fallback value

def payload_from_db(row: dict, docs: dict, cfg: dict) -> dict:
    # Get raw occupation value (anything can come)
    raw_occupation = sval(row.get("driver_occupation"))

    # ✅ Case-insensitive matching
    normalized_raw = raw_occupation.strip().lower() if raw_occupation else ""

    # Try to find exact match ignoring case
    form_occupation_value = next(
        (valid for valid in valid_occupations if valid.lower() == normalized_raw),
        DEFAULT_OCCUPATION
    )

    # ✅ Continue flow (never breaks)
    return {
        "record_id": sval(row.get("id") or "quote"),
        "base_url": cfg.get("base_url"),
        "username": cfg.get("username"),
        "password": cfg.get("password"),

        "dni_scheme": sval(row.get("dni_scheme") or cfg.get("default_dni_scheme")),
        "policy_type": sval(row.get("policy_type") or "INDIVIDUAL"),
        "ncb": sval(row.get("ncb") or "0"),
        "current_insurance_type": sval(row.get("current_insurance_type") or "COMPREHENSIVE"),

        "email": sval(row.get("email")),
        "insured_mobile": normalize_mobile_uae(row.get("mobile")),
        "insured_name": sval(row.get("full_name")),
        "nationality": sval(row.get("nationality") or "INDIA"),
        "emirates_id": format_eid(row.get("emirates_id")),
        "gender": sval(row.get("gender") or "Male"),
        "dob_driver": as_date(row.get("dob")),
        "emirates_id_expiry": as_date(row.get("emirates_id_expiry")),
        "license_number": sval(row.get("license_number")),
        "license_issue_place": sval(row.get("license_issue_place") or "Dubai"),
        "license_issue_date": as_date(row.get("license_issue_date")),
        "license_expiry_date": as_date(row.get("license_expiry_date")),
        "tcf_number": sval(row.get("tcf_number")),
        "po_box": sval(row.get("po_box")),
        "po_box_location": sval(row.get("po_box_location") or "Dubai"),

        # ✅ This field will always be valid, never crash, never break
        "driver_occupation": form_occupation_value,

        "vehicle_usage": sval(row.get("vehicle_usage") or "PRIVATE"),
        "chassis_no": sval(row.get("chassis_no")),
        "passenger_count": sval(row.get("passenger_count") or "4"),
        "transaction_type": sval(row.get("transaction_type") or "New Vehicle Registration"),
        "registration_issue_place": sval(row.get("registration_issue_place") or "Dubai"),
        "registered_type": sval((row.get("registered_type") or "PRIVATE").upper()),
        "plate_code": sval(row.get("plate_code") or "1"),
        "plate_number": sval(row.get("plate_number")),
        "first_reg_date": as_date(row.get("first_reg_date")),
        "previous_policy_expiry": as_date(row.get("previous_policy_expiry")),
        "engine_number": sval(row.get("engine_number")),
        "vehicle_colour": sval(row.get("vehicle_color") or "BEIGE-WHITE"),

        "mulkiya_front_path": docs.get("mulkiya_front"),
        "mulkiya_back_path":  docs.get("mulkiya_back"),
        "emirates_id_path":   docs.get("eid_front"),
        "emirates_id_back_path": docs.get("eid_back"),
        "driving_license_path": docs.get("dl_front"),
        "driving_license_back_path": docs.get("dl_back"),
    }
