#!/usr/bin/env python3
"""
Root convenience entrypoint for data ingestion.
Usage:
  py -3.11 ingest.py --file test_source1.tsv --source S1 --batch-size 10000
"""
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
TARGET_SCRIPT = ROOT_DIR / "backend2" / "backend2" / "entitynet-backend" / "scripts" / "ingest.py"

if not TARGET_SCRIPT.is_file():
    raise FileNotFoundError(f"Target script not found: {TARGET_SCRIPT}")

import runpy
runpy.run_path(str(TARGET_SCRIPT), run_name="__main__")
