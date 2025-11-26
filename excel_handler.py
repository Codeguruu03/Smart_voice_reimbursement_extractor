# excel_handler.py
import os
from datetime import datetime
from typing import Dict, Tuple

import pandas as pd

EXCEL_FILE = "reimbursement_invoices.xlsx"


def load_or_create_excel() -> pd.DataFrame:
    """
    Load existing Excel file or create a new one with the required columns.
    """
    if os.path.exists(EXCEL_FILE):
        return pd.read_excel(EXCEL_FILE)

    # Define columns
    columns = [
        "Record ID",
        "Timestamp",
        "Invoice Number",
        "Vendor Name",
        "Invoice Date",
        "Total Amount",
        "GST Number",
        "Item Description",
        "Item Quantity",
        "Price Per Item",
        "Tax Amount",
        "Net Payable Amount",
        "Payment Mode",
        "Customer Name",
    ]

    df = pd.DataFrame(columns=columns)
    df.to_excel(EXCEL_FILE, index=False)
    return df


def is_duplicate_invoice(invoice_number: str, df: pd.DataFrame) -> bool:
    """
    Check if invoice number already exists in the master sheet.
    """
    if not invoice_number:
        return False
    return invoice_number in df["Invoice Number"].astype(str).values


def append_invoice_record(fields: Dict[str, str]) -> Tuple[int, pd.DataFrame]:
    """
    Append a new invoice row with auto-increment Record ID and timestamp.
    Returns (new_record_id, updated_df).
    """
    df = load_or_create_excel()

    # Duplicate check is done outside before calling this function ideally
    current_max_id = df["Record ID"].max() if not df.empty else 0
    if pd.isna(current_max_id):
        current_max_id = 0
    new_id = int(current_max_id) + 1

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    new_row = {
        "Record ID": new_id,
        "Timestamp": now,
    }
    new_row.update(fields)

    df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
    df.to_excel(EXCEL_FILE, index=False)

    return new_id, df
