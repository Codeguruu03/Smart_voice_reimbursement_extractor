# Smart Invoice Reimbursement Extractor

This project implements the **Assignment 3: Smart Invoice Reimbursement Extractor**. :contentReference[oaicite:1]{index=1}  

## Features

- Upload invoices in **PDF / JPG / PNG**
- Supports **single-page & multi-page** invoices
- Uses **two OCR engines**:
  - Tesseract
  - EasyOCR
- Cleans OCR text (rule-based) and provides an **LLM prompt** for advanced cleanup
- Extracts fields:
  - Invoice Number
  - Vendor Name
  - Invoice Date (DD/MM/YYYY)
  - Total Amount
  - GST Number
  - Item Description
  - Item Quantity
  - Price Per Item
  - Tax Amount
  - Net Payable Amount
  - Payment Mode (Cash/UPI/Bank)
  - Customer Name
- Writes each invoice as **one row** into `reimbursement_invoices.xlsx`
  - Auto-creates the file if it doesn't exist
  - `Record ID` (auto-increment)
  - `Timestamp` column
- **Data validation**:
  - Missing values → user can manually fill
  - Conflicting values between OCR engines → user chooses correct one
  - Duplicate invoice number → entry rejected
- **Logging** in `invoice_log.txt`:
  - Upload time
  - Extracted fields
  - Manual corrections
  - Exceptions
- **UI** built with **Streamlit**:
  - Drag & drop file upload
  - Field-wise comparison (Tesseract vs EasyOCR)
  - Editable fields before saving
  - “Save to Excel” button

## Installation

1. Create and activate a virtual environment (optional but recommended)

```bash
# Windows (PowerShell)
python -m venv venv
.\venv\Scripts\activate

# Linux/macOS
python3 -m venv venv
source venv/bin/activate
