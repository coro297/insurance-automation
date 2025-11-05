# replace imports
import os, json, yaml, time, importlib, requests
from pathlib import Path
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
import tempfile
import shutil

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

def read_yaml(p: Path):
    if not p.exists(): return {}
    with open(p, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}

def ensure_dir(p: Path):
    p.mkdir(parents=True, exist_ok=True)

def download_file_from_url(url: str, local_dir: Path) -> Path | None:
    """Downloads a file from a URL to a local directory."""
    if not url:
        return None
    try:
        # Get the filename from the URL
        filename = Path(url.split('/')[-1])
        local_path = local_dir / filename

        with requests.get(url, stream=True) as r:
            r.raise_for_status()
            with open(local_path, 'wb') as f:
                for chunk in r.iter_content(chunk_size=8192):
                    f.write(chunk)
        
        print(f"[OK] Downloaded {url} to {local_path}")
        return local_path
    except requests.exceptions.RequestException as e:
        print(f"[ERROR] Failed to download {url}: {e}")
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

    # --- documents: download from public URLs to temp dir ---
    doc_urls = get_docs(None, lead["id"]) # returns public URLs
    
    # Create a temporary directory for all files for this run
    with tempfile.TemporaryDirectory() as temp_run_dir_str:
        temp_run_dir = Path(temp_run_dir_str)
        
        # Download documents into a 'docs' sub-folder
        temp_docs_dir = temp_run_dir / "docs"
        ensure_dir(temp_docs_dir)
        
        docs_local_paths = {}
        for k, url in doc_urls.items():
            local_path = download_file_from_url(url, temp_docs_dir)
            if local_path:
                docs_local_paths[k] = str(local_path)
        print(f"[DEBUG] Local document paths: {docs_local_paths}")

        # Artifacts will be saved in an 'artifacts' sub-folder
        artifacts_dir = temp_run_dir / "artifacts"
        ensure_dir(artifacts_dir)

        run_id = create_run(None, lead, str(artifacts_dir))
        add_event(None, run_id, "ROUTER", "ROUTER_START", "IN_PROGRESS", json.dumps({"insurer": insurer}))

        # choose adapter + runner signature
        if insurer == "adamjee":
            payload = A_ADJ.payload_from_db(lead, docs_local_paths, cfg)
            run_mod, run_fun, sig = "insurer_adamjee", "run_adamjee_flow", ("page", "payload", "artifacts")
        elif insurer == "alsagr":
            payload = A_ALS.payload_from_db(lead, docs_local_paths, cfg, str(artifacts_dir))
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

        cfg['artifacts_dir'] = str(artifacts_dir)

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

            try:
                add_event(None, run_id, "RUNNER", "RUNNER_START", "IN_PROGRESS", insurer)

                mod = importlib.import_module(f".insurers.{run_mod}", package=__package__)
                func = getattr(mod, run_fun)

                outcome = {} # Initialize outcome
                if sig == ("page", "payload", "artifacts"):
                    outcome = func(page, payload, str(artifacts_dir))
                elif sig == ("page", "cfg", "payload"):
                    outcome = func(page, cfg, payload)
                elif sig == ("page", "payload"):
                    outcome = func(page, payload)
                else:
                    raise RuntimeError("Bad runner signature mapping")

                # --- Save artifacts locally ---
                if isinstance(outcome, dict):
                    shot_local_path = outcome.get("screenshot")
                    pdf_local_path  = outcome.get("quote_pdf")
                    
                    if shot_local_path and Path(shot_local_path).exists():
                        add_artifact(None, run_id, "screenshot", str(shot_local_path))
                    
                    if pdf_local_path and Path(pdf_local_path).exists():
                        add_artifact(None, run_id, "pdf", str(pdf_local_path))

                add_event(None, run_id, "RUNNER", "FINISHED", "SUCCESS")
                set_lead_status(None, lead["id"], "COMPLETED", "Run complete")
                finish_run(None, run_id, "SUCCESS")

            except Exception as e:
                add_event(None, run_id, "RUNNER", "FAILED", "FAILED", f"{type(e).__name__}: {e}")
                try:
                    fail_shot_local_path = artifacts_dir / f"{lead['id']}_FAIL.png"
                    page.screenshot(path=fail_shot_local_path, full_page=True)
                    add_artifact(None, run_id, "screenshot", str(fail_shot_local_path), "failure")
                except Exception as e_shot:
                    print(f"[WARN] Failed to take failure screenshot: {e_shot}")
                set_lead_status(None, lead["id"], "FAILED", str(e))
                finish_run(None, run_id, "FAILED")
            finally:
                context.close()
                browser.close()

if __name__ == "__main__":
    main()