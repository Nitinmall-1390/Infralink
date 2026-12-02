"""
Infralink Pluggable Parser Framework.

Base parser interface and implementations for different document types:
- CSVParser: Generic CSV/TSV business records
- InvoiceParser: GST Tax Invoices
- GSTReturnParser: GSTR-1/3B returns
- FSSAIParser: Food Safety licenses
- MCAParser: Ministry of Corporate Affairs filings
"""

import csv
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Iterator, BinaryIO, TextIO
from pathlib import Path
import json


@dataclass
class ParsedRecord:
    """Normalized output from any parser."""
    source_record_id: str
    source_department: str
    name: str
    normalized_name: str
    address: Optional[str] = None
    normalized_address: Optional[str] = None
    country: Optional[str] = None
    phone: Optional[str] = None
    pan: Optional[str] = None
    gst: Optional[str] = None
    cin: Optional[str] = None
    fssai: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    raw_text: Optional[str] = None


class BaseParser(ABC):
    """Abstract base class for all document parsers."""
    
    # Subclasses must define these
    SUPPORTED_TYPES: List[str] = []  # MIME types or file extensions
    PARSER_NAME: str = "base"
    
    def __init__(self, source_department: str = "UNKNOWN"):
        self.source_department = source_department
    
    @abstractmethod
    def parse(self, file: BinaryIO | TextIO | str | Path) -> Iterator[ParsedRecord]:
        """
        Parse a document and yield normalized records.
        
        Args:
            file: File path, file object, or raw content string
            
        Yields:
            ParsedRecord objects
        """
        pass
    
    @abstractmethod
    def detect(self, file: BinaryIO | TextIO | str | Path) -> bool:
        """
        Detect if this parser can handle the given file.
        
        Returns:
            True if parser can handle this file type
        """
        pass
    
    def _generate_record_id(self, record: Dict, prefix: str = "") -> str:
        """Generate a stable record ID from content."""
        import hashlib
        content = json.dumps(record, sort_keys=True, default=str)
        return f"{prefix}{hashlib.md5(content.encode()).hexdigest()[:12]}"
    
    def _normalize_identifiers(self, record: Dict) -> Dict:
        """Extract and normalize PAN, GST, CIN, FSSAI from record."""
        text = json.dumps(record, default=str).upper()
        
        # PAN: 5 letters, 4 digits, 1 letter
        pan_match = re.search(r'\b([A-Z]{5}[0-9]{4}[A-Z])\b', text)
        
        # GST: 2 digits, 5 letters, 4 digits, 1 letter, 1 digit/letter, Z, 1 digit/letter
        gst_match = re.search(r'\b([0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z])\b', text)
        
        # CIN: L/U + 5 digits + 2 letters + 4 digits + 3 letters + 6 digits
        cin_match = re.search(r'\b([LUu][0-9]{5}[A-Za-z]{2}[0-9]{4}[A-Za-z]{3}[0-9]{6})\b', text)
        
        # FSSAI: 14 digits starting with 1 or 2
        fssai_match = re.search(r'\b([12]\d{13})\b', text)
        
        return {
            "pan": pan_match.group(1) if pan_match else None,
            "gst": gst_match.group(1) if gst_match else None,
            "cin": cin_match.group(1).upper() if cin_match else None,
            "fssai": fssai_match.group(1) if fssai_match else None,
        }


class CSVParser(BaseParser):
    """Parser for CSV/TSV business record files."""
    
    SUPPORTED_TYPES = [".csv", ".tsv", "text/csv", "text/tab-separated-values"]
    PARSER_NAME = "csv"
    
    def __init__(self, source_department: str = "CSV", delimiter: str = None):
        super().__init__(source_department)
        self.delimiter = delimiter
    
    def detect(self, file: BinaryIO | TextIO | str | Path) -> bool:
        if isinstance(file, (str, Path)):
            path = Path(file)
            return path.suffix.lower() in [".csv", ".tsv"]
        # For file objects, check first line for delimiters
        return True  # Will try to parse
    
    def parse(self, file: BinaryIO | TextIO | str | Path) -> Iterator[ParsedRecord]:
        if isinstance(file, (str, Path)):
            path = Path(file)
            with open(path, 'r', encoding='utf-8-sig', errors='replace') as f:
                yield from self._parse_file(f, path.suffix.lower())
        elif hasattr(file, 'read'):
            # File object - need to handle both text and binary
            if 'b' in getattr(file, 'mode', ''):
                import io
                file = io.TextIOWrapper(file, encoding='utf-8-sig', errors='replace')
            yield from self._parse_file(file, ".csv")
        else:
            # String content
            import io
            yield from self._parse_file(io.StringIO(file), ".csv")
    
    def _parse_file(self, file: TextIO, ext: str) -> Iterator[ParsedRecord]:
        # Auto-detect delimiter
        first_line = file.readline()
        file.seek(0)
        
        if self.delimiter:
            delimiter = self.delimiter
        elif ext == ".tsv" or "\t" in first_line:
            delimiter = "\t"
        else:
            delimiter = ","
        
        reader = csv.DictReader(file, delimiter=delimiter)
        
        # Normalize column names
        field_map = self._map_columns(reader.fieldnames or [])
        
        for row in reader:
            # Skip empty rows
            if not any(v for v in row.values() if v and str(v).strip()):
                continue
            
            record = self._extract_record(row, field_map)
            if record:
                yield record
    
    def _map_columns(self, fieldnames: List[str]) -> Dict[str, str]:
        """Map input columns to standard fields."""
        field_map = {}
        for col in fieldnames:
            clean = col.strip().lower()
            if clean in ["entity_id", "id", "record_id", "source_id", "sr_no", "sno"]:
                field_map["entity_id"] = col
            elif clean in ["business_name", "name", "company_name", "firm_name", "trade_name"]:
                field_map["business_name"] = col
            elif clean in ["business_address", "address", "reg_address", "registered_address", "full_address"]:
                field_map["business_address"] = col
            elif clean in ["country", "nation", "geo", "state"]:
                field_map["country"] = col
            elif clean in ["phone", "mobile", "telephone", "contact_no"]:
                field_map["phone"] = col
            elif clean in ["pan", "pan_number", "permanent_account_number"]:
                field_map["pan"] = col
            elif clean in ["gst", "gstin", "gst_number", "gst_in"]:
                field_map["gst"] = col
            elif clean in ["cin", "cin_number", "corporate_identification_number"]:
                field_map["cin"] = col
            elif clean in ["department", "source_department", "dept", "registry"]:
                field_map["department"] = col
            elif clean in ["fssai", "fssai_number", "fssai_license", "license_number"]:
                field_map["fssai"] = col
        
        return field_map
    
    def _extract_record(self, row: Dict, field_map: Dict) -> Optional[ParsedRecord]:
        from app.utils.normalization import normalize_business_name, normalize_address, generate_blocking_keys
        
        # Required: business name
        name_col = field_map.get("business_name")
        if not name_col or not row.get(name_col):
            return None
        
        raw_name = str(row[name_col]).strip()
        if not raw_name or len(raw_name) < 2:
            return None
        
        norm_name = normalize_business_name(raw_name)
        if not norm_name or len(norm_name) < 2:
            return None
        
        # Address
        addr_col = field_map.get("business_address")
        raw_addr = str(row[addr_col]).strip() if addr_col and row.get(addr_col) else ""
        norm_addr, postal = normalize_address(raw_addr) if raw_addr else ("", None)
        
        # Country
        country_col = field_map.get("country")
        country = str(row[country_col]).strip().upper() if country_col and row.get(country_col) else "INDIA"
        
        # Identifiers
        ids = self._normalize_identifiers(row)
        pan = str(row[field_map["pan"]]).strip().upper() if field_map.get("pan") and row.get(field_map["pan"]) else ids.get("pan")
        gst = str(row[field_map["gst"]]).strip().upper() if field_map.get("gst") and row.get(field_map["gst"]) else ids.get("gst")
        cin = str(row[field_map["cin"]]).strip().upper() if field_map.get("cin") and row.get(field_map["cin"]) else ids.get("cin")
        fssai = str(row[field_map["fssai"]]).strip() if field_map.get("fssai") and row.get(field_map["fssai"]) else ids.get("fssai")
        
        # Phone
        phone_col = field_map.get("phone")
        phone = str(row[phone_col]).strip() if phone_col and row.get(phone_col) else None
        
        # Source department (from CSV column if present, else parser default)
        dept_col = field_map.get("department")
        row_dept = str(row[dept_col]).strip() if dept_col and row.get(dept_col) else ""
        source_dept = row_dept or self.source_department

        # Source record ID
        id_col = field_map.get("entity_id")
        source_record_id = str(row[id_col]).strip() if id_col and row.get(id_col) else self._generate_record_id(row, "CSV")
        
        return ParsedRecord(
            source_record_id=source_record_id,
            source_department=source_dept,
            name=raw_name,
            normalized_name=norm_name,
            address=raw_addr or None,
            normalized_address=norm_addr or None,
            country=country,
            phone=phone,
            pan=pan,
            gst=gst,
            cin=cin,
            fssai=fssai,
            metadata={
                "name_key": generate_blocking_keys(norm_name)[0],
                "phonetic_key": generate_blocking_keys(norm_name)[1],
                "postal_code": postal,
                "original_columns": {k: v for k, v in row.items() if k not in field_map.values()},
            },
            raw_text=json.dumps(row, default=str),
        )


class InvoiceParser(BaseParser):
    """Parser for GST Tax Invoices (PDF/Image OCR text)."""
    
    SUPPORTED_TYPES = [".pdf", ".png", ".jpg", ".jpeg", ".txt", "application/pdf", "image/png", "image/jpeg"]
    PARSER_NAME = "invoice"
    
    def detect(self, file: BinaryIO | TextIO | str | Path) -> bool:
        if isinstance(file, (str, Path)):
            path = Path(file)
            if path.suffix.lower() in [".pdf", ".png", ".jpg", ".jpeg"]:
                return True
        # For text content, check for invoice keywords
        return False
    
    def parse(self, file: BinaryIO | TextIO | str | Path) -> Iterator[ParsedRecord]:
        # For now, parse text content (OCR output)
        # PDF/Image parsing would need pdfplumber, pytesseract, etc.
        if isinstance(file, (str, Path)):
            with open(file, 'r', encoding='utf-8', errors='replace') as f:
                text = f.read()
        elif hasattr(file, 'read'):
            text = file.read()
            if isinstance(text, bytes):
                text = text.decode('utf-8', errors='replace')
        else:
            text = str(file)
        
        # Extract supplier and buyer info
        from backend.ingestion.parsers import parse_gst_invoice_text
        parsed = parse_gst_invoice_text(text)
        
        # Yield supplier record
        supplier = parsed.get("supplier", {})
        if supplier.get("name") and supplier["name"] != "Unknown Supplier":
            yield ParsedRecord(
                source_record_id=self._generate_record_id(supplier, "INV-SUP-"),
                source_department=self.source_department,
                name=supplier["name"],
                normalized_name=normalize_business_name(supplier["name"]),
                address=None,
                pan=supplier.get("pan"),
                gst=supplier.get("gstin"),
                phone=supplier.get("phone"),
                metadata={
                    "role": "supplier",
                    "invoice_number": parsed.get("metadata", {}).get("invoice_number"),
                    "invoice_date": parsed.get("metadata", {}).get("invoice_date"),
                    "total_amount": parsed.get("metadata", {}).get("total_amount"),
                },
                raw_text=text[:500],
            )
        
        # Yield buyer record
        buyer = parsed.get("buyer", {})
        if buyer.get("gstin"):
            yield ParsedRecord(
                source_record_id=self._generate_record_id(buyer, "INV-BUY-"),
                source_department=self.source_department,
                name=f"Buyer ({buyer['gstin']})",  # Name not always in invoice
                normalized_name="",
                gst=buyer.get("gstin"),
                pan=buyer.get("pan"),
                metadata={
                    "role": "buyer",
                    "invoice_number": parsed.get("metadata", {}).get("invoice_number"),
                    "invoice_date": parsed.get("metadata", {}).get("invoice_date"),
                },
                raw_text=text[:500],
            )


class GSTReturnParser(BaseParser):
    """Parser for GSTR-1 / GSTR-3B return data."""
    
    SUPPORTED_TYPES = [".json", ".xlsx", ".xls", "application/json"]
    PARSER_NAME = "gst_return"
    
    def detect(self, file: BinaryIO | TextIO | str | Path) -> bool:
        if isinstance(file, (str, Path)):
            path = Path(file)
            return path.suffix.lower() in [".json", ".xlsx", ".xls"]
        return False
    
    def parse(self, file: BinaryIO | TextIO | str | Path) -> Iterator[ParsedRecord]:
        if isinstance(file, (str, Path)):
            path = Path(file)
            if path.suffix.lower() == ".json":
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
            else:
                # Excel - would need openpyxl
                raise NotImplementedError("Excel parsing not yet implemented")
        elif hasattr(file, 'read'):
            content = file.read()
            if isinstance(content, bytes):
                content = content.decode('utf-8')
            data = json.loads(content)
        else:
            data = json.loads(str(file))
        
        # GSTR-1 B2B invoices structure
        if isinstance(data, dict) and "b2b" in data:
            for invoice in data["b2b"]:
                yield from self._parse_b2b_invoice(invoice)
        
        # GSTR-1 B2C invoices
        if isinstance(data, dict) and "b2c" in data:
            for invoice in data["b2c"]:
                yield from self._parse_b2c_invoice(invoice)
    
    def _parse_b2b_invoice(self, invoice: Dict) -> Iterator[ParsedRecord]:
        from app.utils.normalization import normalize_business_name, generate_blocking_keys
        
        # Supplier (ctin = counter-party GSTIN)
        cstin = invoice.get("ctin", "").strip().upper()
        cfs = invoice.get("cfs", "").strip()  # counter-party name
        
        if cstin:
            yield ParsedRecord(
                source_record_id=self._generate_record_id(invoice, "GSTR-SUP-"),
                source_department=self.source_department,
                name=cfs or f"GST Supplier {cstin}",
                normalized_name=normalize_business_name(cfs) if cfs else "",
                gst=cstin,
                pan=self._gst_to_pan(cstin),
                metadata={
                    "return_type": "GSTR1_B2B",
                    "invoice_number": invoice.get("inv", ""),
                    "invoice_date": invoice.get("dt", ""),
                    "value": invoice.get("val", 0),
                },
            )
    
    def _parse_b2c_invoice(self, invoice: Dict) -> Iterator[ParsedRecord]:
        # B2C doesn't have counter-party GSTIN
        pass
    
    def _gst_to_pan(self, gst: str) -> Optional[str]:
        """Extract PAN from GSTIN (chars 3-12)."""
        if gst and len(gst) >= 13:
            return gst[2:12]  # 3rd to 12th char (0-indexed 2:12)
        return None


class FSSAIParser(BaseParser):
    """Parser for FSSAI license documents."""
    
    SUPPORTED_TYPES = [".pdf", ".png", ".jpg", ".jpeg", ".txt"]
    PARSER_NAME = "fssai"
    
    def detect(self, file: BinaryIO | TextIO | str | Path) -> bool:
        if isinstance(file, (str, Path)):
            path = Path(file)
            return path.suffix.lower() in [".pdf", ".png", ".jpg", ".jpeg", ".txt"]
        return False
    
    def parse(self, file: BinaryIO | TextIO | str | Path) -> Iterator[ParsedRecord]:
        if isinstance(file, (str, Path)):
            with open(file, 'r', encoding='utf-8', errors='replace') as f:
                text = f.read()
        elif hasattr(file, 'read'):
            text = file.read()
            if isinstance(text, bytes):
                text = text.decode('utf-8', errors='replace')
        else:
            text = str(file)
        
        from backend.ingestion.parsers import parse_fssai_license_text
        parsed = parse_fssai_license_text(text)
        
        business = parsed.get("business", {})
        if business.get("name"):
            yield ParsedRecord(
                source_record_id=self._generate_record_id(business, "FSSAI-"),
                source_department=self.source_department,
                name=business["name"],
                normalized_name=normalize_business_name(business["name"]),
                address=None,
                fssai=business.get("fssai_id"),
                phone=business.get("phone"),
                metadata={
                    "license_type": "FSSAI",
                },
                raw_text=text[:500],
            )


class MCAParser(BaseParser):
    """Parser for MCA (Ministry of Corporate Affairs) filings."""
    
    SUPPORTED_TYPES = [".pdf", ".html", ".htm", ".txt"]
    PARSER_NAME = "mca"
    
    def detect(self, file: BinaryIO | TextIO | str | Path) -> bool:
        if isinstance(file, (str, Path)):
            path = Path(file)
            return path.suffix.lower() in [".pdf", ".html", ".htm", ".txt"]
        return False
    
    def parse(self, file: BinaryIO | TextIO | str | Path) -> Iterator[ParsedRecord]:
        if isinstance(file, (str, Path)):
            with open(file, 'r', encoding='utf-8', errors='replace') as f:
                text = f.read()
        elif hasattr(file, 'read'):
            text = file.read()
            if isinstance(text, bytes):
                text = text.decode('utf-8', errors='replace')
        else:
            text = str(file)
        
        from backend.ingestion.parsers import parse_mca_filing_text
        parsed = parse_mca_filing_text(text)
        
        business = parsed.get("business", {})
        if business.get("name"):
            yield ParsedRecord(
                source_record_id=self._generate_record_id(business, "MCA-"),
                source_department=self.source_department,
                name=business["name"],
                normalized_name=normalize_business_name(business["name"]),
                cin=business.get("cin"),
                pan=business.get("pan"),
                metadata={
                    "filing_type": "MCA",
                },
                raw_text=text[:500],
            )


# ─── Parser Registry ────────────────────────────────────────────────────────

class ParserRegistry:
    """Registry for managing and selecting parsers."""
    
    def __init__(self):
        self._parsers: Dict[str, BaseParser] = {}
        self._register_defaults()
    
    def _register_defaults(self):
        """Register built-in parsers."""
        self.register(CSVParser())
        self.register(InvoiceParser())
        self.register(GSTReturnParser())
        self.register(FSSAIParser())
        self.register(MCAParser())
    
    def register(self, parser: BaseParser):
        """Register a parser instance."""
        self._parsers[parser.PARSER_NAME] = parser
    
    def get_parser(self, name: str) -> Optional[BaseParser]:
        """Get parser by name."""
        return self._parsers.get(name)
    
    def detect_and_parse(self, file: BinaryIO | TextIO | str | Path, source_department: str = "AUTO") -> Iterator[ParsedRecord]:
        """
        Auto-detect file type and parse with appropriate parser.
        
        Args:
            file: File to parse
            source_department: Source department (overrides parser default)
            
        Yields:
            ParsedRecord objects
        """
        # Try each parser's detect method
        for parser in self._parsers.values():
            if parser.detect(file):
                # Create new instance with correct source_department
                parser_instance = parser.__class__(source_department)
                yield from parser_instance.parse(file)
                return
        
        # Fallback to CSV parser
        parser = CSVParser(source_department)
        yield from parser.parse(file)


# Global registry instance
parser_registry = ParserRegistry()


# ─── Convenience Functions ──────────────────────────────────────────────────

def parse_file(file: BinaryIO | TextIO | str | Path, source_department: str = "AUTO") -> Iterator[ParsedRecord]:
    """Parse a file using auto-detection."""
    return parser_registry.detect_and_parse(file, source_department)


def get_parser(name: str) -> Optional[BaseParser]:
    """Get a specific parser by name."""
    return parser_registry.get_parser(name)


def list_parsers() -> List[str]:
    """List available parser names."""
    return list(parser_registry._parsers.keys())