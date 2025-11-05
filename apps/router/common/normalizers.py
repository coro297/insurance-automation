import re

def sval(x): 
    return "" if x is None else str(x).strip()

def normalize_mobile_uae(m: str, fix_leading_zero=True, local_len=10) -> str:
    m = sval(m)
    digits = "".join(ch for ch in m if ch.isdigit())
    if not digits: return m
    if fix_leading_zero and len(digits) == local_len - 1 and not digits.startswith("0"):
        return "0" + digits
    if len(digits) == local_len and digits.startswith("0"):
        return digits
    if digits.startswith("971") and "5" in digits[3:]:
        i = digits.find("5", 3)
        cand = "0" + digits[i:i+9]
        return cand[:10]
    return digits

def format_eid(e: str) -> str:
    raw = re.sub(r"\D+", "", sval(e))
    return f"{raw[0:3]}-{raw[3:7]}-{raw[7:14]}-{raw[14:]}" if len(raw) == 15 else sval(e)

def as_date(s: str) -> str:
    # pass-through: your runners accept dd/mm/yyyy or dd-mm-yyyy; keep raw
    return sval(s)

def as_date_hyphen(s: str) -> str:
    s = sval(s)
    return s.replace("/", "-")
