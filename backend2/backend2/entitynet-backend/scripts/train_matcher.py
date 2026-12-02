#!/usr/bin/env python3
"""
Train the TF-IDF name matcher on real business names.

Usage (PowerShell):
  py -3.11 scripts/train_matcher.py --file c:/Users/asus/Infralink/train_source1.tsv
  py -3.11 scripts/train_matcher.py --file c:/Users/asus/Infralink/test_source1.tsv

The script streams names from the TSV, fits a character n-gram TF-IDF
vectorizer, and saves the model to:
  app/services/siamese_tfidf.pkl

Note: train_source1.tsv has the same schema as test_source1.tsv -- it is NOT
a labeled pairs file. We use self-supervised fitting (no match/non-match labels
are required or fabricated).
"""

import argparse
import csv
import sys
from pathlib import Path

# Add backend root to path
SCRIPT_DIR  = Path(__file__).resolve().parent
BACKEND_DIR = SCRIPT_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.services.siamese_model import SiameseMatcher


def load_names(file_path: str) -> list[str]:
    path = Path(file_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"File not found: {path}")

    names = []
    with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
        first = f.readline()
        f.seek(0)
        delimiter = "\t" if "\t" in first else ","
        reader = csv.DictReader(f, delimiter=delimiter)

        # Detect name column
        headers = [h.strip().lower() for h in (reader.fieldnames or [])]
        name_col = None
        for candidate in ["business_name", "name", "company_name"]:
            if candidate in headers:
                # Map back to original header
                name_col = (reader.fieldnames or [])[headers.index(candidate)]
                break

        if not name_col:
            raise ValueError(f"No name column found. Headers: {reader.fieldnames}")

        print(f"Reading names from column '{name_col}' …")
        for row in reader:
            val = (row.get(name_col) or "").strip()
            if val:
                names.append(val)

    return names


def main():
    parser = argparse.ArgumentParser(description="Train TF-IDF matcher on real business names.")
    parser.add_argument("--file", "-f", required=True, help="Path to TSV/CSV file.")
    args = parser.parse_args()

    print("=" * 60)
    print(">>> INFRALINK — TF-IDF MATCHER TRAINING")
    print("=" * 60)

    names = load_names(args.file)
    print(f"Loaded {len(names):,} names from {args.file}")

    matcher = SiameseMatcher()
    result  = matcher.train(names)

    if "error" in result:
        print(f"[ERROR] {result['error']}")
        sys.exit(1)

    print("\n[SUCCESS] Model trained and saved.")
    print(f"  Corpus size    : {result['corpus_size']:,} unique names")
    print(f"  Vocabulary size: {result['vocabulary_size']:,} n-gram features")
    print(f"  Model saved to : {result['model_path']}")
    print("=" * 60)


if __name__ == "__main__":
    main()
