import sqlite3
import time

DB = 'database/automation.db'
con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row

# --- CONFIG (Adamjee portal creds) ---
con.execute("""
INSERT OR REPLACE INTO configs(insurer, base_url, username, password, headless, timeout_ms)
VALUES(?,?,?,?,?,?)
""", (
  'adamjee',
  'https://mportaluae.adamjeeinsurance.com/',
  'AMIN_33',
  'Sajid@741#',
  0,          # headless: 0 = show browser (good for testing)
  60000
))

# --- LEAD (all fields Adamjee flow reads; extra fields are fine/ignored) ---
lead_id = 'LEAD-ADJ-002'
con.execute("DELETE FROM lead_documents WHERE lead_id=?", (lead_id,))
con.execute("DELETE FROM leads WHERE id=?", (lead_id,))

columns = [
  "id", "insurer", "status",
  "full_name", "email", "mobile", "dob", "gender", "nationality", "nationality_code",
  "address", "po_box", "city", "emirates_id", "emirates_id_expiry",
  "license_number", "tcf_number", "license_issue_date", "license_expiry_date",
  "registration_place", "chassis_no", "engine_number", "vehicle_colour",
  "weight_empty", "weight_full", "claim_free_years"
]

tcf_number = f"12213355{int(time.time())}"

values = (
  lead_id, 'adamjee', 'PENDING',
  'Bobby Rajan', 'qc@autotradetech.com', '0523781053', '30/05/1986', 'Male', 'INDIA', 'IND',
  'Al Karama, Dubai, UAE', '380006', 'Dubai', '784-1986-2334656-0', '01/01/2028',
  '4288280', 12238362, '15/06/2022', '15/06/2029',
  'Dubai', 'KMHCT41c5eu'
  '504012', 'Z322012', 'BIEGE',
  '1500', '3500', '0-0'
)

con.execute(f"""
INSERT INTO leads({','.join(columns)}) VALUES ({','.join(['?'] * len(columns))})
""", values)

con.commit()
con.close()
print('Seeded Adamjee lead:', lead_id)