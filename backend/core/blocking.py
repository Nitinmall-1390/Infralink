"""
Infralink National Multi-Key Blocking Engine.
Generates blocking keys that partition millions of records into small, high-precision candidate sets.

Blocking Keys Generated:
1. Exact Identifiers (GSTIN, PAN, Phone)
2. Phonetic Name + Pincode Key (e.g. S650_560001)
3. Name Prefix Blocking Key (first 3 alphanumeric tokens, 16 chars)
4. Phonetic Soundex Key (primary name Soundex)
5. State Partition Key (derived from GSTIN first 2 digits or pincode state map)
"""

import re
from typing import Optional, Dict, List, Any
from backend.core.normalization import (
    normalize_business_name,
    normalize_address,
    normalize_phone,
    normalize_pan,
    parse_gstin,
    extract_pincode,
)


def _soundex(token: str) -> str:
    """Computes standard Soundex (1 letter + 3 digits)."""
    if not token or not token.isalpha():
        return "Z000"
    token = token.upper()
    first_letter = token[0]
    
    mapping = {
        "B": "1", "F": "1", "P": "1", "V": "1",
        "C": "2", "G": "2", "J": "2", "K": "2", "Q": "2", "S": "2", "X": "2", "Z": "2",
        "D": "3", "T": "3",
        "L": "4",
        "M": "5", "N": "5",
        "R": "6",
    }
    
    encoded = [first_letter]
    prev = mapping.get(first_letter, "0")
    for char in token[1:]:
        code = mapping.get(char, "0")
        if code != "0" and code != prev:
            encoded.append(code)
            prev = code
        elif code == "0":
            prev = "0"
            
    res = "".join(encoded)
    res = (res + "0000")[:4]
    return res


def generate_blocking_keys(
    name: str,
    address: Optional[str] = None,
    phone: Optional[str] = None,
    pan: Optional[str] = None,
    gstin: Optional[str] = None,
    pincode: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Generates multi-attribute blocking keys for a business record.
    Returns:
        {
            "name_key": str,
            "phonetic_key": str,
            "phone_key": Optional[str],
            "pan_key": Optional[str],
            "gstin_key": Optional[str],
            "state_key": Optional[str],
            "phonetic_pincode_key": Optional[str],
        }
    """
    norm_name = normalize_business_name(name, strip_legal=True)
    tokens = [t for t in norm_name.split() if len(t) > 1]
    
    # 1. Name key (alphanumeric compact of first 2-3 significant tokens, max 16 chars)
    if tokens:
        name_key = ("".join(tokens[:3]))[:16].upper()
        phonetic_key = _soundex(tokens[0])
    else:
        name_key = "UNKNOWN"
        phonetic_key = "Z000"

    # 2. Pincode
    if not pincode and address:
        pincode = extract_pincode(address)

    # 3. Phonetic + Pincode key
    phonetic_pincode_key = f"{phonetic_key}_{pincode}" if pincode else None

    # 4. Phone key
    phone_key = normalize_phone(phone)

    # 5. GSTIN & State key
    gst_info = parse_gstin(gstin)
    gstin_key = gst_info["gstin"] if gst_info["valid"] else None
    state_key = gst_info["state_code"] if gst_info["valid"] else None

    # 6. PAN key (either explicit or derived from GSTIN)
    pan_key = normalize_pan(pan) or gst_info.get("pan")

    return {
        "name_key": name_key,
        "phonetic_key": phonetic_key,
        "phone_key": phone_key,
        "pan_key": pan_key,
        "gstin_key": gstin_key,
        "state_key": state_key,
        "phonetic_pincode_key": phonetic_pincode_key,
    }
