import sqlite3
import os

db_file = 'database/automation.db'
schema_file = 'database/schema.sql'

# Delete the old database file if it exists
if os.path.exists(db_file):
    os.remove(db_file)

# Create and connect to the new database
con = sqlite3.connect(db_file)
con.row_factory = sqlite3.Row

# Create tables from schema
with open(schema_file) as f:
    con.executescript(f.read())

# 1) Config for DNI
con.execute("""
INSERT OR REPLACE INTO configs(insurer,base_url,username,password,headless,timeout_ms,default_dni_scheme)
VALUES('dni','https://portal.dni.ae/Web/sign-in','DNISLS003001','Sajid#@!147',0,60000,
'(65S) Comprehensive Standard (For Vehicle Value Up To 250,000)')
""")

con.commit()
con.close()
print('Database schema and DNI config seeded.')
