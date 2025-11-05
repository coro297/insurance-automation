# apps/router/common/db.py  (MySQL version)
import os, json
from pathlib import Path
from contextlib import contextmanager
import pymysql
from dotenv import load_dotenv

# Load env from project root then router/config (if present)
ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
load_dotenv(Path(__file__).resolve().parents[1] / "config" / ".env")

def _get_conn():
    return pymysql.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", ""),
        database=os.getenv("MYSQL_DATABASE", "insurance_automation"),
        charset="utf8mb4",
        autocommit=True,
        cursorclass=pymysql.cursors.DictCursor,
    )

@contextmanager
def _cursor():
    conn = _get_conn()
    try:
        with conn.cursor() as cur:
            yield cur
    finally:
        conn.close()

# ------------------- public helpers (same names where possible) -------------------

def get_one_pending(conn_ignored=None):
    """Keep the old name for compatibility, but select READY (new contract)."""
    sql = "SELECT * FROM leads WHERE status=%s ORDER BY created_at ASC LIMIT 1"
    with _cursor() as cur:
        cur.execute(sql, ("READY",))
        row = cur.fetchone()
    return dict(row) if row else None

def get_docs(conn_ignored, id: str) -> dict:
    """
    Returns a dict of adapter-friendly keys -> relative path from DB,
    auto-normalizing doc_type constants saved by Node:
      EMIRATESID_FRONT -> eid_front, etc.
    """
    sql = "SELECT doc_type, path FROM lead_documents WHERE id=%s"
    with _cursor() as cur:
        cur.execute(sql, (id,))
        rows = cur.fetchall()

    def norm_key(dt: str) -> str:
        dt = (dt or "").strip().upper()
        mapping = {
            "EMIRATESID_FRONT": "eid_front",
            "EMIRATESID_BACK": "eid_back",
            "DRIVINGLICENSE_FRONT": "dl_front",
            "DRIVINGLICENSE_BACK": "dl_back",
            "MULKIYA_FRONT": "mulkiya_front",
            "MULKIYA_BACK": "mulkiya_back",
        }
        if dt in mapping: return mapping[dt]
        # also accept legacy lowercase keys unchanged
        return dt.lower()

    return { norm_key(r["doc_type"]): r["path"] for r in rows }

def get_cfg(conn_ignored, insurer: str) -> dict:
    sql = "SELECT * FROM configs WHERE insurer=%s"
    with _cursor() as cur:
        cur.execute(sql, (insurer,))
        row = cur.fetchone()
    if not row: return {}
    cfg = dict(row)
    extra = cfg.get("extra_config")
    if extra:
        try:
            cfg.update(json.loads(extra))
        except Exception:
            pass
    return cfg

def create_run(conn_ignored, lead: dict, artifacts_dir: str) -> int:
    sql = "INSERT INTO runs (id, insurer, status, artifacts_dir) VALUES (%s,%s,'PROCESSING',%s)"
    with _cursor() as cur:
        cur.execute(sql, (lead["id"], lead.get("insurer") or "UNKNOWN", artifacts_dir))
        cur.execute("SELECT LAST_INSERT_ID() AS id")
        rid = cur.fetchone()["id"]
    return rid

def add_event(conn_ignored, run_id: int, component: str, event: str, status: str, details: str = ""):
    sql = "INSERT INTO events (run_id, component, event, status, details) VALUES (%s,%s,%s,%s,%s)"
    with _cursor() as cur:
        cur.execute(sql, (run_id, component[:32], event[:64], status[:32], details or ""))

def add_artifact(conn_ignored, run_id: int, kind: str, path: str, note: str = ""):
    sql = "INSERT INTO artifacts (run_id, kind, path, note) VALUES (%s,%s,%s,%s)"
    with _cursor() as cur:
        cur.execute(sql, (run_id, kind[:32], path, (note or "")[:255]))

def finish_run(conn_ignored, run_id: int, status: str):
    mapped = "DONE" if status.upper() in ("SUCCESS","COMPLETED","DONE") else "ERROR"
    sql = "UPDATE runs SET status=%s, finished_at=NOW() WHERE u_id=%s"
    with _cursor() as cur:
        cur.execute(sql, (mapped, run_id))

def set_lead_status(conn_ignored, id: str, status: str, note: str = ""):
    # Normalize to COMPLETED/FAILED/IN_PROGRESS/READY
    st = status.upper()
    if st == "SUCCESS": st = "COMPLETED"
    sql = "UPDATE leads SET status=%s, note=%s, updated_at=NOW() WHERE id=%s"
    with _cursor() as cur:
        cur.execute(sql, (st, note or "", id))