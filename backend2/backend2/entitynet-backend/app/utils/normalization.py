import re
import unicodedata
from typing import Optional, Tuple


MOJIBAKE_MAP = {
    "PrAcsident": "President",
    "prAcsident": "president",
    "Ã©": "é",
    "Ã¨": "è",
    "Ã ": "à",
    "Ã§": "ç",
    "Ãª": "ê",
    "Ã´": "ô",
    "Ã¢": "â",
    "Ã®": "î",
    "Ã¯": "ï",
    "Ã«": "ë",
    "Ã¹": "ù",
    "Ã»": "û",
    "Â": "",
    "â€™": "'",
    "â€œ": '"',
    "â€": '"',
    "â€“": "-",
    "â€”": "-",
}


def clean_mojibake(text: str) -> str:
    """Clean common encoding artifacts and normalize unicode to NFKC."""
    if not text:
        return ""
    for bad, good in MOJIBAKE_MAP.items():
        if bad in text:
            text = text.replace(bad, good)
    return unicodedata.normalize("NFKC", text).strip()


LEGAL_SUFFIX_PATTERNS = [
    r"\bprivate\s+limited\b",
    r"\bprivate\s+ltd\.?",
    r"\bpvt\.?\s*limited\b",
    r"\bpvt\.?\s*ltd\.?",
    r"\bpvt\b\.?",
    r"\bprivate\b",
    r"\bpltd\b\.?",
    r"\blimited\s+liability\s+partnership\b",
    r"\bllp\b\.?",
    r"\blimited\s+liability\s+company\b",
    r"\bllc\b\.?",
    r"\bincorporated\b",
    r"\binc\b\.?",
    r"\bcorporation\b",
    r"\bcorp\b\.?",
    r"\bsoci[eé]t[eé]\s+[aà]\s+responsabilit[eé]\s+limit[eé]e\b",
    r"\bsarl\b\.?",
    r"\bsoci[eé]t[eé]\s+par\s+actions\s+simplifi[eé]e\s+unipersonnelle\b",
    r"\bsasu\b\.?",
    r"\bsas\b\.?",
    r"\bltd\b\.?",
    r"\blimited\b",
    r"\bcompany\b",
    r"\bco\b\.?",
]


def normalize_business_name(name: str) -> str:
    """
    Standardize business names:
    - Fix mojibake and normalize unicode NFKC
    - Case fold to lower
    - Strip noise symbols (<<, >>, @, *, #, etc.)
    - Canonicalize business-type nouns (preserving distinctiveness: Traders vs Industries vs Enterprises)
    - Strip common legal entity suffixes (Pvt Ltd, LLP, LLC, Inc, Corp, Limited)
    - Collapse extra whitespace
    """
    if not name:
        return ""

    text = clean_mojibake(name)
    text = text.lower()

    # Remove enclosing symbols like << >> or brackets
    text = re.sub(r"^[<\(\[\{'\"]+|[>\)\]\}'\"]+$", " ", text)

    # Canonicalize common business-type words without erasing them
    text = re.sub(r"\bpharma\b", "pharmaceuticals", text)
    text = re.sub(r"\belectronics?\b", "electronics", text)
    text = re.sub(r"\btextiles?\b", "textiles", text)
    text = re.sub(r"\bent\b\.?", "enterprise", text)
    text = re.sub(r"\benterpri[sz]es?\b", "enterprise", text)
    text = re.sub(r"\btraders?\b", "trading", text)
    text = re.sub(r"\binds?\b\.?", "industry", text)
    text = re.sub(r"\bindustries\b", "industry", text)

    # Strip legal entity suffixes
    for pattern in LEGAL_SUFFIX_PATTERNS:
        text = re.sub(pattern, " ", text)

    # Replace all non-alphanumeric chars with spaces
    text = re.sub(r"[^\w\s]", " ", text)

    # Collapse multiple whitespace
    normalized = " ".join(text.split()).strip()
    return normalized


# Common address token expansions
ADDRESS_ABBREVIATIONS = {
    r"\brd\b\.?": "road",
    r"\bst\b\.?": "street",
    r"\bave\b\.?|\bav\b\.?": "avenue",
    r"\bdr\b\.?": "drive",
    r"\bblvd\b\.?": "boulevard",
    r"\bapt\b\.?": "apartment",
    r"\bste\b\.?": "suite",
    r"\bfl\b\.?|\bflr\b\.?": "floor",
    r"\bbldg\b\.?": "building",
    r"\bno\b\.?": "number",
}

POSTAL_CODE_REGEX = re.compile(
    r"\b([1-8][0-9]{5}|[0-9]{5}(?:-[0-9]{4})?|[a-z][0-9][a-z]\s?[0-9][a-z][0-9])\b",
    re.IGNORECASE,
)


def normalize_address(address: str) -> Tuple[str, Optional[str]]:
    """
    Normalize address strings and extract postal code if present.
    Returns: (normalized_address, postal_code)
    """
    if not address:
        return ("", None)

    cleaned = clean_mojibake(address)
    lower = cleaned.lower()

    # Extract postal code
    postal_code = None
    postal_match = POSTAL_CODE_REGEX.search(lower)
    if postal_match:
        postal_code = postal_match.group(1).upper().replace(" ", "")

    # Expand common abbreviations
    norm_addr = lower
    for pattern, replacement in ADDRESS_ABBREVIATIONS.items():
        norm_addr = re.sub(pattern, replacement, norm_addr)

    # Remove excessive punctuation
    norm_addr = re.sub(r"[^\w\s,-]", " ", norm_addr)
    norm_addr = " ".join(norm_addr.split()).strip()

    return (norm_addr, postal_code)


def soundex(text: str) -> str:
    """
    Compute American Soundex code for a word / phrase.
    Returns standard 4-character phonetic key (e.g. 'Z120').
    """
    clean = re.sub(r"[^a-zA-Z]", "", text).upper()
    if not clean:
        return "Z000"

    first_char = clean[0]
    mapping = {
        "B": "1", "F": "1", "P": "1", "V": "1",
        "C": "2", "G": "2", "J": "2", "K": "2", "Q": "2", "S": "2", "X": "2", "Z": "2",
        "D": "3", "T": "3",
        "L": "4",
        "M": "5", "N": "5",
        "R": "6",
    }

    digits = [first_char]
    prev_code = mapping.get(first_char, "0")

    for ch in clean[1:]:
        code = mapping.get(ch, "0")
        if code != "0" and code != prev_code:
            digits.append(code)
        prev_code = code

    code_digits = [d for d in digits[1:] if d.isdigit()]
    result = (first_char + "".join(code_digits) + "000")[:4]
    return result


def generate_blocking_keys(normalized_name: str) -> Tuple[str, str]:
    """
    Generate candidate pair blocking keys:
    - name_key: First 3 alphanumeric chars of normalized name (e.g. 'zep')
    - phonetic_key: Soundex code of the first primary token (e.g. 'Z120')
    """
    alnum = re.sub(r"[^a-zA-Z0-9]", "", normalized_name).lower()
    name_key = (alnum + "___")[:3]

    tokens = [t for t in normalized_name.split() if len(t) >= 2]
    first_token = tokens[0] if tokens else normalized_name
    phonetic_key = soundex(first_token)

    return (name_key, phonetic_key)