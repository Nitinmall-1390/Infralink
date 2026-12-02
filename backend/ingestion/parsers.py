"""
Infralink Pluggable Document Parsers.
Extracts business attributes from:
1. GST Tax Invoices (Supplier & Buyer details, GSTIN, Invoice No, Total)
2. FSSAI Licenses (14-digit license, Operator name, Address)
3. MCA Company Documents (21-char CIN, ROC, Registered Office)
4. Generic Municipal & Trade compliance records
"""

import re
from typing import Dict, Any, Optional
from backend.core.normalization import parse_gstin, normalize_pan, normalize_phone, extract_pincode


def parse_gst_invoice_text(text: str) -> Dict[str, Any]:
    """
    Parses OCR or digital text of an Indian GST Tax Invoice.
    Extracts Supplier & Recipient attributes.
    """
    gstin_matches = re.findall(r"\b([0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z])\b", text)
    phone_matches = re.findall(r"\b(?:\+91|0)?[6-9]\d{9}\b", text)
    pan_matches = re.findall(r"\b([A-Z]{5}[0-9]{4}[A-Z])\b", text)
    pin_matches = re.findall(r"\b([1-9][0-9]{5})\b", text)

    # Supplier GSTIN (usually first occurrence)
    supplier_gstin = gstin_matches[0] if len(gstin_matches) > 0 else None
    buyer_gstin = gstin_matches[1] if len(gstin_matches) > 1 else None

    # Supplier Name extraction heuristics
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    supplier_name = lines[0] if lines else "Unknown Supplier"
    # If first line is a title like 'TAX INVOICE', use next non-empty line
    for line in lines[:5]:
        if not re.search(r"tax\s+invoice|bill\s+of\s+supply|invoice|original", line, re.I) and len(line) > 3:
            supplier_name = line
            break

    # Invoice number & date
    inv_num_match = re.search(r"(?:invoice\s*(?:no|number|#)|bill\s*no)[\s:]*([A-Za-z0-9\-\/]+)", text, re.I)
    inv_date_match = re.search(r"(?:invoice\s*date|date)[\s:]*(\d{1,2}[-\/\.]\d{1,2}[-\/\.]\d{2,4})", text, re.I)
    total_match = re.search(r"(?:grand\s*total|total\s*amount|total\s*inr|net\s*amount)[\s:₹Rs\.]*([\d,]+\.?\d*)", text, re.I)

    return {
        "document_type": "GST_TAX_INVOICE",
        "supplier": {
            "name": supplier_name,
            "gstin": supplier_gstin,
            "pan": parse_gstin(supplier_gstin).get("pan") or (pan_matches[0] if pan_matches else None),
            "phone": normalize_phone(phone_matches[0]) if phone_matches else None,
            "pincode": pin_matches[0] if pin_matches else None,
        },
        "buyer": {
            "gstin": buyer_gstin,
            "pan": parse_gstin(buyer_gstin).get("pan") if buyer_gstin else None,
        },
        "metadata": {
            "invoice_number": inv_num_match.group(1) if inv_num_match else None,
            "invoice_date": inv_date_match.group(1) if inv_date_match else None,
            "total_amount": total_match.group(1) if total_match else None,
        },
    }


def parse_fssai_license_text(text: str) -> Dict[str, Any]:
    """
    Parses text of a Food Safety and Standards Authority of India (FSSAI) license.
    """
    lic_match = re.search(r"(?:license\s*number|registration\s*no|fssai\s*(?:no|lic))[\s:]*([12]\d{13})", text, re.I)
    if not lic_match:
        lic_match = re.search(r"\b([12]\d{13})\b", text)

    pin_match = re.search(r"\b([1-9][0-9]{5})\b", text)
    phone_match = re.search(r"\b(?:\+91|0)?[6-9]\d{9}\b", text)

    lines = [l.strip() for l in text.splitlines() if l.strip()]
    operator_name = "Unknown Food Business Operator"
    for l in lines:
        if re.search(r"(?:name\s+of\s+fbo|business\s+name|operator\s+name)[\s:]*(.*)", l, re.I):
            m = re.search(r"(?:name\s+of\s+fbo|business\s+name|operator\s+name)[\s:]*(.*)", l, re.I)
            operator_name = m.group(1).strip()
            break

    return {
        "document_type": "FSSAI_LICENSE",
        "business": {
            "name": operator_name,
            "fssai_id": lic_match.group(1) if lic_match else None,
            "phone": normalize_phone(phone_match.group(0)) if phone_match else None,
            "pincode": pin_match.group(1) if pin_match else None,
        },
    }


def parse_mca_filing_text(text: str) -> Dict[str, Any]:
    """
    Parses text of Ministry of Corporate Affairs (MCA) certificate of incorporation or annual filing.
    """
    cin_match = re.search(r"\b([LUu][0-9]{5}[A-Za-z]{2}[0-9]{4}[A-Za-z]{3}[0-9]{6})\b", text)
    pan_match = re.search(r"\b([A-Z]{5}[0-9]{4}[A-Z])\b", text)
    pin_match = re.search(r"\b([1-9][0-9]{5})\b", text)

    lines = [l.strip() for l in text.splitlines() if l.strip()]
    company_name = lines[0] if lines else "Unknown Company"
    for l in lines:
        if re.search(r"(?:company\s+name|name\s+of\s+company)[\s:]*(.*)", l, re.I):
            m = re.search(r"(?:company\s+name|name\s+of\s+company)[\s:]*(.*)", l, re.I)
            company_name = m.group(1).strip()
            break

    return {
        "document_type": "MCA_FILING",
        "business": {
            "name": company_name,
            "cin": cin_match.group(1).upper() if cin_match else None,
            "pan": pan_match.group(1) if pan_match else None,
            "pincode": pin_match.group(1) if pin_match else None,
        },
    }


def parse_generic_compliance_text(text: str) -> Dict[str, Any]:
    """Fallback extractor extracting identifiers, phone, GST, PAN from any text."""
    gst_match = re.search(r"\b([0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z])\b", text)
    pan_match = re.search(r"\b([A-Z]{5}[0-9]{4}[A-Z])\b", text)
    phone_match = re.search(r"\b(?:\+91|0)?[6-9]\d{9}\b", text)
    pin_match = re.search(r"\b([1-9][0-9]{5})\b", text)

    lines = [l.strip() for l in text.splitlines() if l.strip()]
    name = lines[0] if lines else "Unknown Business"

    return {
        "document_type": "GENERIC_DOCUMENT",
        "business": {
            "name": name,
            "gstin": gst_match.group(1) if gst_match else None,
            "pan": pan_match.group(1) if pan_match else None,
            "phone": normalize_phone(phone_match.group(0)) if phone_match else None,
            "pincode": pin_match.group(1) if pin_match else None,
            "raw_text_snippet": text[:300],
        },
    }
