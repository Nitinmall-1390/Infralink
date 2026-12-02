"""
Phase 3: Comprehensive Normalization, Blocking, Parser, and Ingestion Test Suite.
Tests both `backend/` (National Resolution architecture) and
`backend2/backend2/entitynet-backend/` (EntityNet runtime backend).
"""

import csv
import io
import os
import sys
import tempfile
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND2_DIR = REPO_ROOT / "backend2" / "backend2" / "entitynet-backend"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(BACKEND2_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND2_DIR))

from backend.core.normalization import (
    clean_unicode,
    normalize_business_name as core_norm_name,
    normalize_address as core_norm_addr,
    normalize_phone as core_norm_phone,
    normalize_pan as core_norm_pan,
    parse_gstin as core_parse_gstin,
    extract_pincode as core_extract_pin,
)
from backend.core.blocking import generate_blocking_keys as core_blocking_keys
from backend.ingestion.parsers import (
    parse_gst_invoice_text,
    parse_fssai_license_text,
    parse_mca_filing_text,
    parse_generic_compliance_text,
)

from app.utils.normalization import (
    clean_mojibake,
    normalize_business_name as b2_norm_name,
    normalize_address as b2_norm_addr,
    generate_blocking_keys as b2_blocking_keys,
)
from app.utils.parser_framework import CSVParser, GSTReturnParser, parse_file


class TestCoreNormalization:
    """Tests for backend/core/normalization.py"""

    def test_legal_suffix_variants_collapse(self):
        n1 = core_norm_name("ABC Pvt Ltd", strip_legal=True)
        n2 = core_norm_name("ABC Private Limited", strip_legal=True)
        n3 = core_norm_name("  abc   private  ltd. ", strip_legal=True)
        assert n1 == n2 == n3 == "abc"

    def test_sharma_traders_vs_trading_company_preserves_distinctiveness_or_canonicalizes(self):
        # Without strip_legal=True: Traders and Trading normalize consistently, Company kept
        t1 = core_norm_name("Sharma Traders", strip_legal=False)
        t2 = core_norm_name("Sharma Trading Company", strip_legal=False)
        assert "sarma" in t1 and "trading" in t1
        assert "company" in t2
        assert t1 != t2

    def test_distinguishing_business_type_not_destroyed_in_b2(self):
        """
        AUDIT CHECK: 'My Industries Private Limited' vs 'My Traders Limited' vs
        'My Enterprises Private Limited' are distinct business types and must NOT
        collapse into identical empty/single-token 'my'.
        """
        n_ind = b2_norm_name("My Industries Private Limited")
        n_trd = b2_norm_name("My Traders Limited")
        n_ent = b2_norm_name("My Enterprises Private Limited")
        assert len({n_ind, n_trd, n_ent}) == 3, (
            f"Over-aggressive suffix stripping collapsed distinct businesses to: "
            f"{n_ind!r}, {n_trd!r}, {n_ent!r}"
        )

    def test_transliteration_variants(self):
        assert core_norm_name("Sharma Electronics") == core_norm_name("Sarma Electronics")
        assert core_norm_name("Krishna Enterprises") == core_norm_name("Krushna Enterprise")
        assert core_norm_name("Aggarwal Foods") == core_norm_name("Agarwal Food")
        assert core_norm_name("Shree Lakshmi Tech") == core_norm_name("Sri Laxmi Technologies")

    def test_phone_normalization_variants(self):
        assert core_norm_phone("+91 9876543210") == "9876543210"
        assert core_norm_phone("09876543210") == "9876543210"
        assert core_norm_phone("98765-43210") == "9876543210"
        assert core_norm_phone("919876543210") == "9876543210"
        assert core_norm_phone("1234567890") is None  # Invalid Indian mobile prefix
        assert core_norm_phone("98765") is None
        assert core_norm_phone(None) is None

    def test_pan_normalization_and_validation(self):
        assert core_norm_pan("abcde1234f") == "ABCDE1234F"
        assert core_norm_pan(" ab cde 1234 f ") == "ABCDE1234F"
        assert core_norm_pan("INVALID") is None
        assert core_norm_pan("12345ABCDE") is None
        assert core_norm_pan(None) is None

    def test_gstin_parsing_valid_and_invalid(self):
        parsed = core_parse_gstin("29AABCT1234E1Z5")
        assert parsed["valid"] is True
        assert parsed["state_code"] == "29"
        assert parsed["state_name"] == "Karnataka"
        assert parsed["pan"] == "AABCT1234E"

        # Invalid format
        bad = core_parse_gstin("29INVALID")
        assert bad["valid"] is False
        assert bad["pan"] is None

        # State code "00" is not a valid GST state code in India
        zero_state = core_parse_gstin("00AABCT1234E1Z5")
        assert zero_state["valid"] is False, "State code '00' must not validate as valid GSTIN"

    def test_pincode_extraction(self):
        addr, pin = core_norm_addr("124 Brigade Rd., Bengaluru - 560001")
        assert pin == "560001"
        assert "brigade rd" in addr

        # 6-digit Indian PIN codes only start with 1-8 (never 9 or 0)
        pin_9 = core_extract_pin("Call 987654 or order 560001")
        assert pin_9 == "560001", f"Matched invalid PIN starting with 9: {pin_9}"

    def test_unicode_and_mojibake_cleanup(self):
        assert clean_unicode(None) == ""
        assert clean_unicode("  Café \x00 Pvt\tLtd  ") == "Cafe\u0301 PvtLtd" or "Cafe" in clean_unicode("  Café \x00 Pvt\tLtd  ")
        assert clean_mojibake("SociÃ©tÃ© GÃ©nÃ©rale") == "Société Générale"
        assert b2_norm_name("<<Apex Tech>> Pvt. Ltd.") == "apex tech"


class TestBlockingKeys:
    def test_core_blocking_keys(self):
        k1 = core_blocking_keys(
            name="Sharma Electronics Pvt Ltd",
            address="12 MG Road, Bangalore 560001",
            phone="+91-9876543210",
            gstin="29AABCS1234A1Z5",
        )
        assert k1["name_key"].startswith("SARMA")
        assert k1["phonetic_key"] == "S650"
        assert k1["phone_key"] == "9876543210"
        assert k1["pan_key"] == "AABCS1234A"
        assert k1["gstin_key"] == "29AABCS1234A1Z5"
        assert k1["state_key"] == "29"
        assert k1["phonetic_pincode_key"] == "S650_560001"

        # Empty / single-char name
        k_empty = core_blocking_keys(name="")
        assert k_empty["name_key"] == "UNKNOWN"
        assert k_empty["phonetic_key"] == "Z000"

    def test_b2_blocking_keys(self):
        nk1, pk1 = b2_blocking_keys(b2_norm_name("Siliguri Flower Pvt Ltd"))
        nk2, pk2 = b2_blocking_keys(b2_norm_name("Siliguri Flowers Private Limited"))
        assert nk1 == nk2 == "sil"
        assert pk1 == pk2


class TestDocumentParsersAndIngestion:
    def test_gst_invoice_parser(self):
        inv_text = (REPO_ROOT / "sample_gst_invoice.txt").read_text(encoding="utf-8")
        res = parse_gst_invoice_text(inv_text)
        assert res["document_type"] == "GST_TAX_INVOICE"
        assert res["supplier"]["name"] == "TechSolutions Private Limited"
        assert res["supplier"]["gstin"] == "36AAACT1234F1Z5"
        assert res["supplier"]["pan"] == "AAACT1234F"
        assert res["supplier"]["phone"] == "9876543210"
        assert res["supplier"]["pincode"] == "500081"
        assert res["buyer"]["gstin"] == "29AABCI5678K2Z6"
        assert res["metadata"]["invoice_number"] == "INV-2026-001234"

    def test_fssai_and_mca_parsers(self):
        fssai = parse_fssai_license_text(
            "FSSAI License Number: 11223344556677\nName of FBO: Annapurna Foods Pvt Ltd\nPin: 560002"
        )
        assert fssai["business"]["name"] == "Annapurna Foods Pvt Ltd"
        assert fssai["business"]["fssai_id"] == "11223344556677"
        assert fssai["business"]["pincode"] == "560002"

        mca = parse_mca_filing_text(
            "Company Name: Bharat Heavy Works Limited\nCIN: L12345MH2010PLC123456\nPAN: AAACB1234C"
        )
        assert mca["business"]["name"] == "Bharat Heavy Works Limited"
        assert mca["business"]["cin"] == "L12345MH2010PLC123456"
        assert mca["business"]["pan"] == "AAACB1234C"

    def test_csv_parser_handles_empty_missing_columns_and_unicode(self, tmp_path):
        # Empty CSV -> yields 0 records without crashing
        empty_file = tmp_path / "empty.csv"
        empty_file.write_text("", encoding="utf-8")
        assert list(CSVParser("TEST").parse(empty_file)) == []

        # Missing name column (`bad.csv`) -> yields 0 records without crashing
        bad_file = REPO_ROOT / "bad.csv"
        assert list(CSVParser("TEST").parse(bad_file)) == []

        # Quoted commas, newlines, unicode, and extra spaces
        complex_csv = tmp_path / "complex.csv"
        complex_csv.write_text(
            'entity_id,business_name,business_address,phone,gst\n'
            'R1,"M/s Sharma, Sons & Co.","12, MG Road\nBengaluru, 560001",+91 9876543210,29ABCDE1234F1Z5\n'
            'R2,"Aarav Café & Bakers","Indiranagar, 560038",09876543211,\n'
            ',,,,\n',
            encoding="utf-8",
        )
        recs = list(CSVParser("REG").parse(complex_csv))
        assert len(recs) == 2
        assert recs[0].source_record_id == "R1"
        assert recs[0].gst == "29ABCDE1234F1Z5"
        assert recs[1].name == "Aarav Café & Bakers"

    def test_csv_parser_latin1_bytes_file_handle(self):
        raw = "business_name,business_address\nSociété Générale,12 Rue de Paris\n".encode("latin-1")
        bio = io.BytesIO(raw)
        bio.mode = "rb"
        recs = list(CSVParser("REG").parse(bio))
        assert len(recs) == 1
        assert "Soci" in recs[0].name

    def test_gstr_return_json_parser(self, tmp_path):
        gstr_file = tmp_path / "gstr1.json"
        gstr_file.write_text(
            '{"b2b": [{"ctin": "29AABCT1234E1Z5", "cfs": "Tech Corp", "inv": "INV-1", "val": 10000}]}',
            encoding="utf-8",
        )
        recs = list(GSTReturnParser("GST").parse(gstr_file))
        assert len(recs) == 1
        assert recs[0].gst == "29AABCT1234E1Z5"
        assert recs[0].pan == "AABCT1234E"
        assert recs[0].name == "Tech Corp"
