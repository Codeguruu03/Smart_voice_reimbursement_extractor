# extractor.py
import re
from dataclasses import dataclass, asdict
from typing import Dict, Optional


@dataclass
class InvoiceFields:
    invoice_number: str = ""
    vendor_name: str = ""
    invoice_date: str = ""          # DD/MM/YYYY
    total_amount: str = ""
    gst_number: str = ""
    item_description: str = ""
    item_quantity: str = ""
    price_per_item: str = ""
    tax_amount: str = ""
    net_payable_amount: str = ""
    payment_mode: str = ""
    customer_name: str = ""


def clean_ocr_text_basic(text: str) -> str:
    """
    Basic rule-based cleanup for common OCR mistakes:
    - O/0, I/1, B/8, currency symbols etc.
    This is your BEFORE -> AFTER proof base.
    """
    cleaned = text

    # Normalize Indian currency symbols
    cleaned = cleaned.replace("₹", "Rs.")
    cleaned = cleaned.replace("INR", "Rs.")

    # Fix common character confusions (very conservative)
    cleaned = re.sub(r"\bO(?=\d)", "0", cleaned)   # O at start of digits
    cleaned = re.sub(r"(?<=\d)O\b", "0", cleaned)
    cleaned = re.sub(r"\bI(?=\d)", "1", cleaned)
    cleaned = re.sub(r"(?<=\d)I\b", "1", cleaned)

    # Remove extra noise characters
    cleaned = cleaned.replace("§", "S")
    cleaned = cleaned.replace("|", "")

    # Collapsing multiple spaces/newlines
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{2,}", "\n", cleaned)

    return cleaned


# === LLM PROMPT FOR OCR FIX ===
LLM_OCR_FIX_PROMPT = """
You are an expert at cleaning OCR text from invoices.

Given raw OCR text, you must:
- Fix digit/character confusion: O <-> 0, I <-> 1, B <-> 8, S <-> 5 where it makes numeric or semantic sense.
- Normalize currency to "Rs." for Indian Rupees.
- Remove random symbols (like §, |, ~, *, broken borders).
- Keep all invoice content intact (numbers, names, dates, amounts).
- Do NOT invent any new values not present in the OCR text.
- Preserve line breaks where possible.

Return ONLY the cleaned text, nothing else.

RAW OCR TEXT:
--------------------
{raw_text}
--------------------
"""

def get_llm_prompt_for_text(raw_text: str) -> str:
    """
    Returns the finalized prompt string you can use with any LLM (OpenAI, etc.).
    """
    return LLM_OCR_FIX_PROMPT.format(raw_text=raw_text)


def extract_field(patterns, text: str) -> str:
    """
    Helper: try list of regex patterns; return first match (group 1).
    """
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            return m.group(1).strip()
    return ""


def parse_invoice_text(text: str) -> InvoiceFields:
    """
    Parse the cleaned OCR text into structured fields using simple regex + heuristics.
    You can further tweak patterns based on actual sample invoices.
    """
    inv = InvoiceFields()

    # Invoice Number
    inv.invoice_number = extract_field(
        [
            r"Invoice\s*No\.?\s*[:#]\s*([A-Za-z0-9\-\/]+)",
            r"Invoice\s*Number\s*[:#]\s*([A-Za-z0-9\-\/]+)",
            r"Inv\s*No\.?\s*[:#]\s*([A-Za-z0-9\-\/]+)",
        ],
        text,
    )

    # Invoice Date (try multiple date patterns -> normalize outside if needed)
    inv.invoice_date = extract_field(
        [
            r"Invoice\s*Date\s*[:#]\s*([0-3]?\d[-/][01]?\d[-/][12]\d{3})",
            r"Date\s*[:#]\s*([0-3]?\d[-/][01]?\d[-/][12]\d{3})",
        ],
        text,
    )

    # Vendor Name (very heuristic: look for 'Vendor' or 'From')
    inv.vendor_name = extract_field(
        [
            r"Vendor\s*[:\-]\s*(.+)",
            r"From\s*[:\-]\s*(.+)",
        ],
        text,
    )

    # Customer Name (look for 'To' or 'Customer')
    inv.customer_name = extract_field(
        [
            r"Customer\s*Name\s*[:\-]\s*(.+)",
            r"Customer\s*[:\-]\s*(.+)",
            r"To\s*[:\-]\s*(.+)",
        ],
        text,
    )

    # GST Number
    inv.gst_number = extract_field(
        [
            r"GST\s*No\.?\s*[:\-]\s*([0-9A-Z]{10,15})",
            r"GSTIN\s*[:\-]\s*([0-9A-Z]{10,15})",
        ],
        text,
    )

    # Total Amount / Net Payable
    inv.net_payable_amount = extract_field(
        [
            r"Net\s*Payable\s*Amount\s*[:\-]\s*Rs\.?\s*([\d,]+\.?\d*)",
            r"Net\s*Amount\s*[:\-]\s*Rs\.?\s*([\d,]+\.?\d*)",
            r"Total\s*Payable\s*[:\-]\s*Rs\.?\s*([\d,]+\.?\d*)",
        ],
        text,
    )

    inv.total_amount = extract_field(
        [
            r"Total\s*Amount\s*[:\-]\s*Rs\.?\s*([\d,]+\.?\d*)",
            r"Total\s*[:\-]\s*Rs\.?\s*([\d,]+\.?\d*)",
        ],
        text,
    )

    # Tax Amount
    inv.tax_amount = extract_field(
        [
            r"GST\s*Amount\s*[:\-]\s*Rs\.?\s*([\d,]+\.?\d*)",
            r"Tax\s*Amount\s*[:\-]\s*Rs\.?\s*([\d,]+\.?\d*)",
            r"CGST\s*[:\-]\s*Rs\.?\s*([\d,]+\.?\d*)",
        ],
        text,
    )

    # Payment Mode
    inv.payment_mode = extract_field(
        [
            r"Payment\s*Mode\s*[:\-]\s*(Cash|UPI|Bank|Card)",
            r"Paid\s*Via\s*[:\-]\s*(Cash|UPI|Bank|Card)",
        ],
        text,
    )

    # Item Description + Quantity + Price per Item → Very dependent on your format.
    # As a simple baseline, we try to find a line with something like:
    # DESCRIPTION QTY RATE
    # You can customize this based on sample docs.

    # For now, just put entire text in description as fallback
    inv.item_description = extract_field(
        [
            r"Description\s*[:\-]\s*(.+)",
        ],
        text,
    ) or "Refer invoice line items"

    # These two are very heuristic; you should tweak based on your sample invoices
    inv.item_quantity = extract_field(
        [
            r"Quantity\s*[:\-]\s*([0-9]+)",
            r"Qty\s*[:\-]\s*([0-9]+)",
        ],
        text,
    )

    inv.price_per_item = extract_field(
        [
            r"Price\s*Per\s*Item\s*[:\-]\s*Rs\.?\s*([\d,]+\.?\d*)",
            r"Rate\s*[:\-]\s*Rs\.?\s*([\d,]+\.?\d*)",
        ],
        text,
    )

    return inv


def invoice_fields_to_dict(inv: InvoiceFields) -> Dict[str, str]:
    """
    Convert dataclass to dict with proper column names as expected in Excel.
    """
    d = asdict(inv)
    # Map to proper column titles used in Excel
    return {
        "Invoice Number": d["invoice_number"],
        "Vendor Name": d["vendor_name"],
        "Invoice Date": d["invoice_date"],
        "Total Amount": d["total_amount"],
        "GST Number": d["gst_number"],
        "Item Description": d["item_description"],
        "Item Quantity": d["item_quantity"],
        "Price Per Item": d["price_per_item"],
        "Tax Amount": d["tax_amount"],
        "Net Payable Amount": d["net_payable_amount"],
        "Payment Mode": d["payment_mode"],
        "Customer Name": d["customer_name"],
    }
