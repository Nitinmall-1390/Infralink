#!/usr/bin/env python3
"""
Wrapper forwarding to backend2/backend2/entitynet-backend/scripts/ingest.py
"""
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
TARGET_SCRIPT = ROOT_DIR / "backend2" / "backend2" / "entitynet-backend" / "scripts" / "ingest.py"

if not TARGET_SCRIPT.is_file():
    raise FileNotFoundError(f"Target script not found: {TARGET_SCRIPT}")

# Execute the target ingest script with the same arguments
if str(TARGET_SCRIPT.parent.parent) not in sys.path:
    sys.path.insert(0, str(TARGET_SCRIPT.parent.parent))

import runpy
runpy.run_path(str(TARGET_SCRIPT), run_name="__main__")


