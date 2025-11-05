-- Core lead with superset fields (one row = one quote request)
CREATE TABLE IF NOT EXISTS leads (
  id TEXT PRIMARY KEY,                  -- UUID you insert manually
  insurer TEXT NOT NULL,                -- adamjee | alsagr | methaq | dni
  status TEXT NOT NULL DEFAULT 'PENDING',  -- PENDING|PROCESSING|SUCCESS|FAILED|REVIEW_REQUIRED
  note TEXT,

  -- Person/contacts
  full_name TEXT, email TEXT, mobile TEXT,
  dob TEXT, gender TEXT, nationality TEXT, nationality_code TEXT,
  address TEXT, city TEXT, po_box TEXT,

  -- IDs
  emirates_id TEXT, emirates_id_expiry TEXT,

  -- License / TCF
  license_number TEXT, license_issue_date TEXT, license_expiry_date TEXT, license_issue_place TEXT,
  tcf_number TEXT,

  -- Policy / misc
  policy_type TEXT, insurance_type TEXT, claim_free_years TEXT, ncb TEXT,
  current_insurance_type TEXT, policy_start_date TEXT, dni_scheme TEXT,
  source TEXT, marital_status TEXT, remark TEXT,

  -- Vehicle
  vehicle_make TEXT, vehicle_model TEXT, vehicle_year TEXT,
  chassis_no TEXT, engine_number TEXT, vehicle_colour TEXT, vehicle_mileage TEXT,
  vehicle_usage TEXT, passenger_count TEXT, weight_empty TEXT, weight_full TEXT,

  -- Registration / plate
  registration_place TEXT, registration_issue_place TEXT, transaction_type TEXT,
  registered_type TEXT, plate_source TEXT, plate_code TEXT, plate_number TEXT,
  first_reg_date TEXT, previous_policy_type TEXT, previous_policy_expiry TEXT, previous_policy_number TEXT,
  region TEXT, emirates_city TEXT, po_box_location TEXT, driver_occupation TEXT,

  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Documents linked to a lead (store RELATIVE paths, e.g., docs/Emirates.jpeg)
CREATE TABLE IF NOT EXISTS lead_documents (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  lead_id TEXT NOT NULL,
  doc_type TEXT NOT NULL,   -- eid_front|eid_back|dl_front|dl_back|mulkiya_front|mulkiya_back|passing_paper
  path TEXT NOT NULL,
  mime TEXT,
  checksum TEXT,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (lead_id) REFERENCES leads(id)
);

-- Per-insurer runtime config (for local test; in prod you can move to secret store)
CREATE TABLE IF NOT EXISTS configs (
  insurer TEXT PRIMARY KEY,
  base_url TEXT,
  username TEXT,
  password TEXT,
  headless INTEGER DEFAULT 0,
  timeout_ms INTEGER DEFAULT 60000,
  slow_mo_ms INTEGER DEFAULT 0,
  viewport_w INTEGER DEFAULT 1920,
  viewport_h INTEGER DEFAULT 1080,
  accept_downloads INTEGER DEFAULT 1,
  default_dni_scheme TEXT,
  phone_fix_leading_zero INTEGER DEFAULT 1,
  phone_local_length INTEGER DEFAULT 10
);

-- One run per processing attempt
CREATE TABLE IF NOT EXISTS runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  lead_id TEXT NOT NULL,
  insurer TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'PROCESSING',
  artifacts_dir TEXT,
  started_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  finished_at DATETIME,
  FOREIGN KEY (lead_id) REFERENCES leads(id)
);

-- Timeline of events (router + runner)
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id INTEGER NOT NULL,
  ts DATETIME DEFAULT CURRENT_TIMESTAMP,
  component TEXT,      -- ROUTER|ADAPTER|RUNNER
  event TEXT,          -- e.g., ROUTER_START, DISPATCHED, RUNNER_START, LOGIN_OK, QUOTE_GENERATED, PDF_SAVED, FAILED
  status TEXT,         -- SUCCESS|IN_PROGRESS|FAILED
  details TEXT,
  FOREIGN KEY (run_id) REFERENCES runs(id)
);

-- Files produced
CREATE TABLE IF NOT EXISTS artifacts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id INTEGER NOT NULL,
  kind TEXT,       -- pdf|screenshot|debug
  path TEXT NOT NULL,
  note TEXT,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (run_id) REFERENCES runs(id)
);
