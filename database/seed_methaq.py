import sqlite3

DB = 'database/automation.db'
con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row

# 1) Config
con.execute("""
INSERT OR REPLACE INTO configs(
  insurer, base_url, username, password,
  headless, timeout_ms, slow_mo_ms, accept_downloads,
  viewport_w, viewport_h, phone_fix_leading_zero, phone_local_length
) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
""", (
  'methaq',
  'https://portal.methaq.ae/auth/login',
  'finance@avoninsure.com', 'Sajid!@#147',
  0, 60000, 0, 1,
  1920, 1080, 1, 10
))

# 2) Lead (29 columns)
lead_id = 'LEAD-METHAQ-001'
con.execute("""
INSERT OR REPLACE INTO leads(
  id, insurer, status, note,
  full_name, email, mobile, dob, gender, marital_status,
  source, address, city, po_box,
  emirates_id, emirates_id_expiry,
  tcf_number, license_number, license_issue_date, license_expiry_date,
  insurance_type, claim_free_years, policy_start_date,
  chassis_no, engine_number, vehicle_colour, vehicle_usage,
  registration_place, transaction_type
) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
""", (
  lead_id, 'methaq', 'READY', 'Seed for METHAQ test',
  'Booby Rajan', 'qc@autotradetech.com', '0523781053', '30-05-1986', 'Male', 'Married',
  'Friend Referral', 'Al Karama, Dubai, UAE', 'Dubai', '380006',
  '784-1986-2334656-0', '13/12/2026',
  '15513345', '4288280', '15/06/2022', '15/06/2029',
  'Third Party', '0-0', '',
  'KMHCT41c5eu504012', 'Z322012', 'BIEGE', 'PRIVATE',
  'Dubai', 'New Vehicle Registration'
))

# 3) Docs
docs = [
  ('eid_front',     'docs/Emirates.jpeg'),
  ('eid_back',      'docs/e_back.jpeg'),
  ('dl_front',      'docs/Drivivng.jpeg'),
  ('dl_back',       'docs/d_back.jpeg'),
  ('mulkiya_front', 'docs/MulkiyaFront.jpeg'),
  ('mulkiya_back',  'docs/mulkiyaback.jpeg'),
]
for t,p in docs:
    con.execute("INSERT INTO lead_documents(lead_id, doc_type, path) VALUES(?,?,?)", (lead_id, t, p))

con.commit(); con.close()
print('Seeded METHAQ lead:', lead_id)
