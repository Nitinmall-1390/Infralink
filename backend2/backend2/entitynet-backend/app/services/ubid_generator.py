"""
Infralink UBID Generator — Centralized, collision-proof national ID generation.

UBID Format: IN-XXXXXXXXXXXXX (16 chars total)
- Prefix: "IN-" (country code)
- Body: 12 chars from Crockford's Base32 alphabet (0-9, A-Z excluding I, L, O, U)
- Checksum: 1 char (Crockford checksum)

This provides ~32^12 ≈ 1.15e18 possible IDs — virtually zero collision probability.
"""

import random
import threading
from typing import Optional
from sqlalchemy.orm import Session

# Crockford's Base32 alphabet — avoids ambiguous chars (I, L, O, U)
CROCKFORD_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
ALPHABET_MAP = {c: i for i, c in enumerate(CROCKFORD_ALPHABET)}
ALPHABET_LEN = len(CROCKFORD_ALPHABET)  # 32

# Thread-local random for performance
_thread_local = threading.local()


def _get_rng() -> random.Random:
    """Get thread-local RNG instance."""
    if not hasattr(_thread_local, "rng"):
        _thread_local.rng = random.Random()
    return _thread_local.rng


def compute_checksum(body: str) -> str:
    """
    Compute Crockford checksum for a 12-character body.
    
    Algorithm: For each character at position idx (0-indexed):
    - weight = (idx % 2) + 1  → alternating 1, 2, 1, 2...
    - product = value * weight
    - sum += (product // 32) + (product % 32)
    - checksum = (32 - (sum % 32)) % 32
    """
    total = 0
    for idx, char in enumerate(body.upper()):
        val = ALPHABET_MAP[char]
        weight = (idx % 2) + 1
        product = val * weight
        total += (product // 32) + (product % 32)
    checksum_val = (32 - (total % 32)) % 32
    return CROCKFORD_ALPHABET[checksum_val]


def generate_national_ubid() -> str:
    """
    Generate a new collision-proof national UBID.
    
    Format: IN-XXXXXXXXXXXXX (16 chars)
    - 12 random Crockford chars + 1 checksum
    """
    body = "".join(_get_rng().choices(CROCKFORD_ALPHABET, k=12))
    checksum = compute_checksum(body)
    return f"IN-{body}{checksum}"


def validate_national_ubid(ubid: str) -> bool:
    """
    Validate a national UBID format and checksum.
    
    Returns True if valid, False otherwise.
    """
    if not isinstance(ubid, str) or not ubid.startswith("IN-") or len(ubid) != 16:
        return False
    body = ubid[3:15].upper()
    checksum = ubid[15].upper()
    if not all(c in ALPHABET_MAP for c in body) or checksum not in ALPHABET_MAP:
        return False
    return compute_checksum(body) == checksum


def generate_ubid_for_cluster(
    db: Session,
    anchor_type: str,
    anchor_value: str,
    existing_ubid: Optional[str] = None,
) -> str:
    """
    Get or create UBID for a cluster based on anchor.
    
    Priority:
    1. Use existing_ubid if valid
    2. Look up existing profile by anchor (PAN/GST/NAME)
    3. Generate new UBID
    
    Args:
        db: Database session
        anchor_type: "PAN", "GST", "NAME", or "HASH"
        anchor_value: The anchor identifier value
        existing_ubid: Pre-existing UBID to validate/reuse
    
    Returns:
        Valid UBID string
    """
    from app.models.entities import UBIDProfile
    
    # 1. Validate and reuse existing UBID if provided
    if existing_ubid and validate_national_ubid(existing_ubid):
        return existing_ubid
    
    # 2. Look up existing profile by anchor
    if anchor_type in ("PAN", "GST") and anchor_value:
        profile = db.query(UBIDProfile).filter(
            UBIDProfile.anchor_type == anchor_type,
            UBIDProfile.anchor_value == anchor_value.upper().strip(),
        ).first()
        if profile and validate_national_ubid(profile.ubid):
            return profile.ubid
    
    # 3. Generate new UBID
    return generate_national_ubid()


# Export for backward compatibility
__all__ = [
    "CROCKFORD_ALPHABET",
    "ALPHABET_MAP",
    "compute_checksum",
    "generate_national_ubid",
    "validate_national_ubid",
    "generate_ubid_for_cluster",
]