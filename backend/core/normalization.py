"""
Infralink India-Specific Normalization Engine.
Handles:
- Transliteration variants: Sharma/Sarma, Krishna/Krushna, Choudhary/Chaudhary, etc.
- Standard legal suffixes: Pvt Ltd, Limited, LLP, Enterprises, Traders, Industries.
- Pincode-aware address normalization & extraction (6-digit Indian PIN).
- GSTIN parsing (first 2 digits = state code, chars 2..12 = PAN).
- 10-digit Indian mobile number normalization.
- PAN normalization (10-char alphanumeric).
"""

import re
import unicodedata
from typing import Optional, Tuple, Dict, Any

# ── Transliteration & Phonetic Variant Maps for Indian Business Names ────────
TRANSLITERATION_MAP = [
    (r"\bsharma\b", "sarma"),
    (r"\bkrishna\b", "krushna"),
    (r"\bchoudhary\b", "chaudhary"),
    (r"\bchowdhary\b", "chaudhary"),
    (r"\bchoudhury\b", "chaudhary"),
    (r"\bagarwal\b", "agrawal"),
    (r"\baggarwal\b", "agrawal"),
    (r"\bverma\b", "varma"),
    (r"\bgupta\b", "guptha"),
    (r"\breddy\b", "reddi"),
    (r"\brao\b", "rau"),
    (r"\blakshmi\b", "laxmi"),
    (r"\bjain\b", "jaina"),
    (r"\bsingh\b", "singha"),
    (r"\bprasad\b", "prasada"),
    (r"\bvishnu\b", "visnu"),
    (r"\bshree\b", "sri"),
    (r"\bshri\b", "sri"),
    (r"\bsree\b", "sri"),
]

# ── Business Suffix Normalization & Canonicalization ─────────────────────────
BUSINESS_SYNONYMS = [
    (r"\bpharma\b", "pharmaceuticals"),
    (r"\bpharmaceutical\b", "pharmaceuticals"),
    (r"\belectronics?\b", "electronics"),
    (r"\btextiles?\b", "textiles"),
    (r"\bent\b\.?", "enterprise"),
    (r"\benterprize?s?\b", "enterprise"),
    (r"\benterprises\b", "enterprise"),
    (r"\bhotels?\b", "hotel"),
    (r"\bfoods?\b", "food"),
    (r"\bproducts?\b", "product"),
    (r"\bfarms?\b", "farm"),
    (r"\btraders?\b", "trading"),
    (r"\btrading\b", "trading"),
    (r"\binds?\b\.?", "industry"),
    (r"\bindustries\b", "industry"),
    (r"\bautomobiles?\b", "motors"),
    (r"\bmotor\b", "motors"),
    (r"\bagencies\b", "agency"),
    (r"\bservices?\b", "service"),
    (r"\btechnologies\b", "technology"),
    (r"\btech\b", "technology"),
    (r"\bsolutions\b", "solution"),
    (r"\bassociates\b", "associate"),
]

# Strip corporate entity suffixes for matching similarity
LEGAL_SUFFIX_STOPWORDS = [
    r"\bpvt\.?\s*ltd\.?",
    r"\bpvt\.?\s*limited\b",
    r"\bprivate\s+limited\b",
    r"\bprivate\s+ltd\.?",
    r"\bprivate\b",
    r"\bpvt\.?\b",
    r"\bltd\.?\b",
    r"\blimited\b",
    r"\bco\.?\b",
    r"\bcompany\b",
    r"\bcorp\b",
    r"\bcorporation\b",
    r"\bllc\b",
    r"\bllp\b",
    r"\binc\.?\b",
    r"\bworld\b",
    r"\bindia\b",
    r"\bbharat\b",
]

# ── GST State Codes (Standard CBIC mapping) ──────────────────────────────────
GST_STATE_CODES = {
    "01": "Jammu & Kashmir", "02": "Himachal Pradesh", "03": "Punjab", "04": "Chandigarh",
    "05": "Uttarakhand", "06": "Haryana", "07": "Delhi", "08": "Rajasthan",
    "09": "Uttar Pradesh", "10": "Bihar", "11": "Sikkim", "12": "Arunachal Pradesh",
    "13": "Nagaland", "14": "Manipur", "15": "Mizoram", "16": "Tripura",
    "17": "Meghalaya", "18": "Assam", "19": "West Bengal", "20": "Jharkhand",
    "21": "Odisha", "22": "Chhattisgarh", "23": "Madhya Pradesh", "24": "Gujarat",
    "26": "Dadra & Nagar Haveli and Daman & Diu", "27": "Maharashtra", "29": "Karnataka",
    "30": "Goa", "31": "Lakshadweep", "32": "Kerala", "33": "Tamil Nadu",
    "34": "Puducherry", "35": "Andaman & Nicobar", "36": "Telangana", "37": "Andhra Pradesh",
    "38": "Ladakh", "97": "Other Territory", "99": "Centre Jurisdiction",
}


def clean_unicode(text: Optional[str]) -> str:
    """Normalize unicode and strip mojibake/garbled characters."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKD", str(text))
    # Remove control characters
    text = "".join(c for c in text if unicodedata.category(c)[0] != "C")
    return text.strip()


def normalize_business_name(name: Optional[str], strip_legal: bool = False) -> str:
    """
    Normalizes an Indian business name:
    - Lowercase, clean unicode
    - Applies transliteration maps (Sharma/Sarma, Krishna/Krushna)
    - Replaces business synonyms
    - Optionally strips legal suffixes (Pvt Ltd, Ltd, LLP)
    """
    clean = clean_unicode(name).lower()
    if not clean:
        return ""

    # Transliteration normalization
    for pattern, repl in TRANSLITERATION_MAP:
        clean = re.sub(pattern, repl, clean)

    # Business synonyms
    for pattern, repl in BUSINESS_SYNONYMS:
        clean = re.sub(pattern, repl, clean)

    if strip_legal:
        for pattern in LEGAL_SUFFIX_STOPWORDS:
            clean = re.sub(pattern, "", clean)

    # Strip punctuation and collapse whitespace
    clean = re.sub(r"[^\w\s]", " ", clean)
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean


def extract_pincode(address: Optional[str]) -> Optional[str]:
    """Extracts a valid 6-digit Indian PIN code (110001 - 855117, first digit 1-8)."""
    if not address:
        return None
    match = re.search(r"\b([1-8][0-9]{5})\b", address)
    return match.group(1) if match else None


def normalize_address(address: Optional[str]) -> Tuple[str, Optional[str]]:
    """
    Normalizes an address and returns (normalized_address, pincode).
    Standardizes road, street, layout, floor, near, opposite tokens.
    """
    clean = clean_unicode(address).lower()
    pincode = extract_pincode(clean)

    subs = [
        (r"\broad\b|\brd\b\.?", "rd"),
        (r"\bstreet\b|\bst\b\.?", "st"),
        (r"\bnagar\b|\bngr\b\.?", "nagar"),
        (r"\bcross\b|\bx\b", "cross"),
        (r"\blayout\b|\blyt\b", "layout"),
        (r"\bfloor\b|\bflr\b", "flr"),
        (r"\bopposite\b|\bopp\b\.?", "opp"),
        (r"\bnear\b|\bnr\b\.?", "nr"),
        (r"\bcomplex\b|\bcplx\b", "complex"),
        (r"\bbuilding\b|\bbldg\b", "bldg"),
        (r"\bindustrial\s+area\b|\bindl\s+area\b|\bia\b", "ind area"),
    ]
    for pattern, repl in subs:
        clean = re.sub(pattern, repl, clean)

    clean = re.sub(r"[^\w\s]", " ", clean)
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean, pincode


def normalize_phone(phone: Optional[str]) -> Optional[str]:
    """
    Normalizes a phone number to standard 10-digit Indian mobile.
    Accepts '+919876543210', '09876543210', '98765-43210', etc.
    Returns 10-digit string if valid mobile (starting with 6, 7, 8, 9), else None.
    """
    if not phone:
        return None
    digits = re.sub(r"\D", "", str(phone))
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]

    if len(digits) == 10 and digits[0] in "6789":
        return digits
    return None


def normalize_pan(pan: Optional[str]) -> Optional[str]:
    """Validates and formats a 10-character PAN (e.g. ABCDE1234F)."""
    if not pan:
        return None
    clean = re.sub(r"[^A-Za-z0-9]", "", str(pan)).upper()
    if len(clean) == 10 and re.match(r"^[A-Z]{5}[0-9]{4}[A-Z]$", clean):
        return clean
    return None


def parse_gstin(gstin: Optional[str]) -> Dict[str, Any]:
    """
    Parses a 15-character Indian GSTIN:
    - 2-digit state code
    - 10-character PAN embedded
    - 1 entity code
    - 'Z'
    - 1 check digit
    """
    if not gstin:
        return {"valid": False, "gstin": None, "state_code": None, "state_name": None, "pan": None}

    clean = re.sub(r"[^A-Za-z0-9]", "", str(gstin)).upper()
    if len(clean) == 15 and re.match(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$", clean):
        state_code = clean[:2]
        if state_code not in GST_STATE_CODES:
            return {"valid": False, "gstin": clean, "state_code": state_code, "state_name": None, "pan": None}
        pan = clean[2:12]
        state_name = GST_STATE_CODES[state_code]
        return {
            "valid": True,
            "gstin": clean,
            "state_code": state_code,
            "state_name": state_name,
            "pan": pan,
        }

    return {"valid": False, "gstin": clean, "state_code": None, "state_name": None, "pan": None}
