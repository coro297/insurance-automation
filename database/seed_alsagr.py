# database/seed_alsagr.py
import sqlite3, json

DB = 'database/automation.db'
con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row

# 1) Config with next_buttons_nth and choose_plan_button_id
# Store as JSON in a text field (SQLite doesn't have JSON type natively)
config_json = json.dumps({
    "next_buttons_nth": {
        "after_basic": 1,
        "after_plan": 2,
        "after_uploads": 3
    },
    "choose_plan_button_id": "btnProd_1000"
})

# Add extra_config column if it doesn't exist
try:
    con.execute("ALTER TABLE configs ADD COLUMN extra_config TEXT")
    print("✅ Added extra_config column to configs table")
except sqlite3.OperationalError:
    print("ℹ️  extra_config column already exists")
    pass

con.execute("""
INSERT OR REPLACE INTO configs(
  insurer, base_url, username, password,
  headless, timeout_ms, slow_mo_ms, accept_downloads,
  viewport_w, viewport_h, phone_fix_leading_zero, phone_local_length,
  extra_config
) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
""", (
  'alsagr',
  'https://portal.alsagrins.ae/Account/Login',
  'ASA7SHAHUL', 'Sajid@357',
  0, 60000, 0, 1,
  1920, 1080, 1, 10,
  config_json
))

# 2) Lead
lead_id = 'LEAD-ALSAGR-001'
cols = [
  "id","insurer","status","note",
  "full_name","email","mobile","dob","gender","nationality","nationality_code",
  "address","city","po_box",
  "emirates_id",
  "license_number","license_issue_date","license_expiry_date",
  "tcf_number",
  "policy_type","vehicle_usage",
  "chassis_no","engine_number","vehicle_colour","vehicle_mileage",
  "transaction_type","plate_source","plate_code","plate_number",
  "first_reg_date","previous_policy_type","previous_policy_expiry",
  "region","emirates_city","po_box_location","driver_occupation"
]
vals = [
  lead_id,'alsagr','READY','Seed for ALSAGR test (DB)',
  'Bobby Rajan','qc@autotradetech.com','0523781053','30/05/1986','Male','India','IND',
  'Al Karama, Dubai, UAE','Dubai','380006',
  '784-1986-2334656-0',
  '4288280','15/06/2022','15/06/2029',
  '15513323',
  'Comprehensive','PRIVATE',
  'MHFBT9F36G6064545','Z322012','GRAY','15',
  'New Vehicle Registration','Dubai','Q','72115',
  '25/09/2023','Comprehensive','23/10/2025',
  'GCC','Dubai','Dubai','Banks'
]
assert len(cols) == len(vals), f"cols={len(cols)} vals={len(vals)} mismatch"
con.execute(f"INSERT OR REPLACE INTO leads({','.join(cols)}) VALUES ({','.join(['?']*len(vals))})", vals)

# 3) Docs
docs = [
  ('mulkiya_front', 'docs/MulkiyaFront.jpeg'),
  ('mulkiya_back',  'docs/mulkiyaback.jpeg'),
  ('eid_front',     'docs/Emirates.jpeg'),
  ('dl_front',      'docs/Drivivng.jpeg'),
]
con.execute("DELETE FROM lead_documents WHERE lead_id=?", (lead_id,))
for t, p in docs:
    con.execute("INSERT INTO lead_documents(lead_id, doc_type, path) VALUES(?,?,?)", (lead_id, t, p))

con.commit()
con.close()
print('✅ Seeded ALSAGR lead:', lead_id)
print('✅ Added config with next_buttons_nth and choose_plan_button_id')