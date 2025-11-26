# logger_utils.py
from datetime import datetime
from typing import Dict, Optional

LOG_FILE = "invoice_log.txt"


def log_event(
    message: str,
    extracted_fields: Optional[Dict[str, str]] = None,
    corrections: Optional[Dict[str, str]] = None,
    exception: Optional[Exception] = None,
):
    """
    Append a log entry to invoice_log.txt
    """
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(f"=== {ts} ===\n")
        f.write(f"MESSAGE: {message}\n")

        if extracted_fields:
            f.write("EXTRACTED FIELDS:\n")
            for k, v in extracted_fields.items():
                f.write(f"  {k}: {v}\n")

        if corrections:
            f.write("CORRECTIONS:\n")
            for k, v in corrections.items():
                f.write(f"  {k}: {v}\n")

        if exception:
            f.write(f"EXCEPTION: {repr(exception)}\n")

        f.write("\n")
