# replace imports
import os, json, yaml, time, importlib
from pathlib import Path
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
import boto3
from botocore.exceptions import ClientError
import tempfile

# DB helpers now MySQL:
from .common.db import (
    get_one_pending, get_docs, get_cfg,
    create_run, add_event, add_artifact, finish_run, set_lead_status
)
from .adapters import adamjee as A_ADJ, alsagr as A_ALS, methaq as A_MET, dni as A_DNI

HERE = Path(__file__).parent
ROOT = HERE.parent.parent

# load both envs if present
load_dotenv(ROOT / ".env")
load_dotenv(HERE / "config" / ".env")

# Configure S3 Client for Cloudflare R2
R2_CLIENT = boto3.client(
    's3',
    endpoint_url=os.getenv('R2_ENDPOINT'),
    aws_access_key_id=os.getenv('R2_ACCESS_KEY_ID'),
    aws_secret_access_key=os.getenv('R2_SECRET_ACCESS_KEY')
)
R2_BUCKET_NAME = os.getenv('R2_BUCKET_NAME')
R2_PUBLIC_URL_BASE = os.getenv('R2_PUBLIC_URL_BASE') # Optional, for constructing public URLs

def read_yaml(p: Path):
    if not p.exists(): return {}
    with open(p, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}

def ensure_dir(p: Path):
    p.mkdir(parents=True, exist_ok=True)

def resolve_under_root(path_like: str) -> Path:
    p = Path(path_like)
    return p if p.is_absolute() else (ROOT / p).resolve()

def download_from_r2(r2_object_key: str, local_dir: Path) -> Path | None:
    """Downloads a file from R2 to a temporary local path."""
    if not r2_object_key:
        return None
    
    # If the path is already a full URL, extract the key
    if r2_object_key.startswith("http://") or r2_object_key.startswith("https://"):
        try:
            # Assuming the key is everything after the bucket name in the URL
            # This is a simplified approach; a more robust solution would parse the URL
            key_parts = r2_object_key.split(f"/{R2_BUCKET_NAME}/")
            if len(key_parts) > 1:
                r2_object_key = key_parts[1]
            else:
                print(f"[WARN] Could not parse R2 object key from URL: {r2_object_key}")
                return None
        except Exception as e:
            print(f"[WARN] Error parsing R2 URL {r2_object_key}: {e}")
            return None

    local_path = local_dir / Path(r2_object_key).name # Use original filename
    try:
        R2_CLIENT.download_file(R2_BUCKET_NAME, r2_object_key, str(local_path))
        print(f"[OK] Downloaded {r2_object_key} to {local_path}")
        return local_path
    except ClientError as e:
        print(f"[ERROR] Failed to download {r2_object_key} from R2: {e}")
        return None

def upload_to_r2(local_file_path: Path, r2_object_key: str) -> str | None:
    """Uploads a local file to R2 and returns its R2 URL."""
    try:
        R2_CLIENT.upload_file(str(local_file_path), R2_BUCKET_NAME, r2_object_key)
        r2_url = f"{R2_PUBLIC_URL_BASE}/{r2_object_key}" if R2_PUBLIC_URL_BASE else r2_object_key
        print(f"[OK] Uploaded {local_file_path} to R2 as {r2_object_key}")
        return r2_url
    except ClientError as e:
        print(f"[ERROR] Failed to upload {local_file_path} to R2: {e}")
        return None

def main():
    app_cfg = read_yaml(HERE / "config" / "app.yml")
    ins_cfg_yaml = read_yaml(HERE / "config" / "insurers.yml")

    # fetch the next READY lead
    lead = get_one_pending(None)
    if not lead:
        print("No READY leads. Exiting.")
        return
    
    set_lead_status(None, lead["id"], "IN_PROGRESS", "Starting automation")

    insurer = (lead.get("insurer") or "").lower().strip()
    if insurer == "alsagar":
        insurer = "alsagr"

    cfg_db = get_cfg(None, insurer) or {}
    cfg_yaml = (ins_cfg_yaml.get(insurer) or {})
    cfg = {**cfg_yaml, **cfg_db}

    # inject creds from environment if present
    env_user = os.getenv(f"{insurer.upper()}_USER")
    env_pass = os.getenv(f"{insurer.upper()}_PASS")
    if env_user: cfg["username"] = env_user
    if env_pass: cfg["password"] = env_pass

    # --- documents: download from R2 to temp dir ---
    docs_r2_paths = get_docs(None, lead["id"]) # returns R2 object keys/URLs
    
    # Create a temporary directory for documents for this run
    with tempfile.TemporaryDirectory() as temp_docs_dir_str:
        temp_docs_dir = Path(temp_docs_dir_str)
        docs_local_paths = {} # This will store local paths to downloaded files
        for k, r2_path in docs_r2_paths.items():
            local_path = download_from_r2(r2_path, temp_docs_dir)
            if local_path:
                docs_local_paths[k] = str(local_path)
        print(f"[DEBUG] Local document paths: {docs_local_paths}")

        # artifacts dir per run
        # Artifacts will be uploaded to R2, so local run_dir is temporary
        artifacts_root = Path(tempfile.mkdtemp()) # Temporary local dir for artifacts
        run_dir = artifacts_root / f"{lead['id']}_{int(time.time())}"
        ensure_dir(run_dir)

        run_id = create_run(None, lead, str(run_dir)) # Store local temp path for now
        add_event(None, run_id, "ROUTER", "ROUTER_START", "IN_PROGRESS", json.dumps({"insurer": insurer}))

        # choose adapter + runner signature
        if insurer == "adamjee":
            payload = A_ADJ.payload_from_db(lead, docs_local_paths, cfg)
            run_mod, run_fun, sig = "insurer_adamjee", "run_adamjee_flow", ("page", "payload", "artifacts")
        elif insurer == "alsagr":
            payload = A_ALS.payload_from_db(lead, docs_local_paths, cfg, str(run_dir))
            run_mod, run_fun, sig = "insurer_alsagr", "run_alsagr_flow", ("page", "payload", "artifacts")
        elif insurer == "methaq":
            payload = A_MET.payload_from_db(lead, docs_local_paths, cfg)
            run_mod, run_fun, sig = "insurer_methaq", "run_methaq_flow", ("page", "payload", "artifacts")
        elif insurer == "dni":
            payload = A_DNI.payload_from_db(lead, docs_local_paths, cfg)
            run_mod, run_fun, sig = "insurer_dni", "run_dni_flow", ("page", "payload", "artifacts")
        else:
            set_lead_status(None, lead["id"], "FAILED", f"Unsupported insurer: {insurer}")
            finish_run(None, run_id, "FAILED")
            return

        add_event(None, run_id, "ADAPTER", "DISPATCHED", "SUCCESS", json.dumps({"keys": list(payload.keys())[:10]}))

        cfg['artifacts_dir'] = str(run_dir) # Pass local temp dir to runners

        # --- browser + run (unchanged) ---
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=bool(cfg.get("headless", False)),
                slow_mo=int(cfg.get("slow_mo_ms", 0))
            )
            context = browser.new_context(
                viewport={"width": int(cfg.get("viewport_w", 1600)), "height": int(cfg.get("viewport_h", 720))},
                accept_downloads=bool(cfg.get("accept_downloads", 1)),
                ignore_https_errors=True,
            )
            page = context.new_page()
            page.set_default_timeout(int(cfg.get("timeout_ms", 60000)))
          #  page.set_viewport_size({'width': 1280, 'height': 720}) 

            try:
                add_event(None, run_id, "RUNNER", "RUNNER_START", "IN_PROGRESS", insurer)

                mod = importlib.import_module(f".insurers.{run_mod}", package=__package__)
                func = getattr(mod, run_fun)

                outcome = {} # Initialize outcome
                if sig == ("page", "payload", "artifacts"):
                    outcome = func(page, payload, str(run_dir))
                elif sig == ("page", "cfg", "payload"):
                    outcome = func(page, cfg, payload)
                elif sig == ("page", "payload"):
                    # This case might need adjustment if artifacts are expected from here
                    # For now, ensure run_dir is passed if artifacts are to be saved
                    outcome = func(page, payload) # Assuming func can handle artifacts without explicit dir if needed
                else:
                    raise RuntimeError("Bad runner signature mapping")

                # --- Upload artifacts to R2 ---
                if isinstance(outcome, dict):
                    shot_local_path = outcome.get("screenshot")
                    pdf_local_path  = outcome.get("quote_pdf")
                    
                    if shot_local_path and Path(shot_local_path).exists():
                        r2_key = f"artifacts/{lead['id']}/{Path(shot_local_path).name}"
                        r2_url = upload_to_r2(Path(shot_local_path), r2_key)
                        if r2_url: add_artifact(None, run_id, "screenshot", r2_url)
                    
                    if pdf_local_path and Path(pdf_local_path).exists():
                        r2_key = f"artifacts/{lead['id']}/{Path(pdf_local_path).name}"
                        r2_url = upload_to_r2(Path(pdf_local_path), r2_key)
                        if r2_url: add_artifact(None, run_id, "pdf", r2_url)
                        
                        # Also upload a generic quote.pdf for easy access from frontend
                        generic_pdf_key = f"{lead['id']}_quote.pdf"
                        upload_to_r2(Path(pdf_local_path), generic_pdf_key)


                add_event(None, run_id, "RUNNER", "FINISHED", "SUCCESS")
                set_lead_status(None, lead["id"], "COMPLETED", "Run complete")
                finish_run(None, run_id, "SUCCESS")

            except Exception as e:
                add_event(None, run_id, "RUNNER", "FAILED", "FAILED", f"{type(e).__name__}: {e}")
                try:
                    fail_shot_local_path = run_dir / f"{lead['id']}_FAIL.png"
                    page.screenshot(path=fail_shot_local_path, full_page=True)
                    
                    r2_key = f"artifacts/{lead['id']}/{fail_shot_local_path.name}"
                    r2_url = upload_to_r2(fail_shot_local_path, r2_key)
                    if r2_url: add_artifact(None, run_id, "screenshot", r2_url, "failure")
                except Exception as e_shot:
                    print(f"[WARN] Failed to take or upload failure screenshot: {e_shot}")
                set_lead_status(None, lead["id"], "FAILED", str(e))
                finish_run(None, run_id, "FAILED")
            finally:
                context.close()
                browser.close()
        
        # Clean up temporary artifact directory
        if artifacts_root.exists():
            import shutil
            shutil.rmtree(artifacts_root)

if __name__ == "__main__":
    main()