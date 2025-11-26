# app.py
import os
import tempfile

import streamlit as st

from ocr_engine import file_to_images, ocr_tess_mode1, ocr_tess_mode2

from extractor import (
    clean_ocr_text_basic,
    parse_invoice_text,
    invoice_fields_to_dict,
    get_llm_prompt_for_text,
)
from excel_handler import load_or_create_excel, is_duplicate_invoice, append_invoice_record
from logger_utils import log_event


st.set_page_config(page_title="Smart Invoice Reimbursement Extractor", layout="wide")

st.title("📄 Smart Invoice Reimbursement Extractor")
st.write("Upload an invoice (PDF / JPG / PNG) and extract structured reimbursement data automatically.")


# --- Sidebar ---
st.sidebar.header("Settings")
ocr_mode = st.sidebar.radio(
    "OCR Engine / Config",
    options=["Tesseract - Mode 1", "Tesseract - Mode 2", "Compare both"],
    index=2,
)

st.sidebar.markdown("---")
st.sidebar.write("LLM prompt for OCR cleaning is generated automatically. You can use it with OpenAI / any LLM.")


uploaded_file = st.file_uploader(
    "Upload Invoice (PDF, JPG, PNG)",
    type=["pdf", "jpg", "jpeg", "png"],
    accept_multiple_files=False,
)

if uploaded_file:
    # Save to temp file
    with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(uploaded_file.name)[1]) as tmp:
        tmp.write(uploaded_file.read())
        temp_path = tmp.name

    st.success(f"File uploaded: {uploaded_file.name}")

    try:
        images = file_to_images(temp_path)
        st.write(f"Pages detected: {len(images)}")

        # Show first page preview
        st.image(images[0], caption="First page preview", use_column_width=True)

        text_mode1 = text_mode2 = None

# --- OCR PROCESSING (two Tesseract modes) ---
        if ocr_mode in ["Tesseract - Mode 1", "Compare both"]:
            with st.spinner("Running Tesseract Mode 1 (psm=3)..."):
                text_mode1 = ocr_tess_mode1(images)

        if ocr_mode in ["Tesseract - Mode 2", "Compare both"]:
            with st.spinner("Running Tesseract Mode 2 (psm=6)..."):
                text_mode2 = ocr_tess_mode2(images)


        # --- RAW TEXT DISPLAY (for screenshots & before/after proof) ---
        st.markdown("### 🔍 Raw OCR Output (Before Cleaning)")

        cols = st.columns(2)
        if text_mode1:
            with cols[0]:
                st.subheader("Tesseract - Mode 1 (psm=3)")
                st.text_area("Mode 1 Raw Text", text_mode1, height=200)
        if text_mode2:
            with cols[1]:
                st.subheader("Tesseract - Mode 2 (psm=6)")
                st.text_area("Mode 2 Raw Text", text_mode2, height=200)


        # Choose which text to base extraction on initially
        base_engine = None
        if ocr_mode == "Tesseract - Mode 1":
            base_engine = "Mode 1"
            base_text = text_mode1
        elif ocr_mode == "Tesseract - Mode 2":
            base_engine = "Mode 2"
            base_text = text_mode2
        else:  # Compare both
            base_engine = st.radio(
                "Choose base engine for initial extraction:",
                ["Mode 1", "Mode 2"],
                index=0,
            )
            base_text = text_mode1 if base_engine == "Mode 1" else text_mode2


        # --- CLEANING + PARSING ---
        cleaned_base_text = clean_ocr_text_basic(base_text or "")

        st.markdown("### ✨ Cleaned OCR Output (After Rule-based Fix)")
        st.text_area("Cleaned Text", cleaned_base_text, height=200)

        # LLM prompt
        with st.expander("📜 LLM Prompt for Advanced OCR Cleaning"):
            prompt = get_llm_prompt_for_text(base_text or "")
            st.code(prompt, language="text")

        base_fields = parse_invoice_text(cleaned_base_text)
        base_dict = invoice_fields_to_dict(base_fields)

        # If compare mode: also parse the other engine and show conflicts
        compare_dict = None
        if ocr_mode == "Compare both" and text_mode1 and text_mode2:
            other_engine = "Mode 2" if base_engine == "Mode 1" else "Mode 1"
            other_text = text_mode2 if base_engine == "Mode 1" else text_mode1
            cleaned_other = clean_ocr_text_basic(other_text or "")
            other_fields = parse_invoice_text(cleaned_other)
            compare_dict = invoice_fields_to_dict(other_fields)

            st.markdown("### ⚖️ Field-wise Comparison (Mode 1 vs Mode 2)")
            rows = []
            for key in base_dict.keys():
                base_val = base_dict.get(key, "")
                other_val = compare_dict.get(key, "")
                rows.append((key, base_val, other_val))

            import pandas as pd
            comp_df = pd.DataFrame(rows, columns=["Field", f"{base_engine}", f"{other_engine}"])
            st.dataframe(comp_df, use_container_width=True)


        # --- DATA VALIDATION / USER CONFIRMATION FORM ---
        st.markdown("### 🧾 Confirm & Correct Extracted Fields")

        with st.form(key="invoice_form"):
            final_values = {}
            corrections = {}

            for field_label, base_value in base_dict.items():
                other_value = compare_dict.get(field_label, "") if compare_dict else ""

                # If both engines produced different non-empty values: ask user to choose
                if compare_dict and base_value and other_value and base_value != other_value:
                    st.write(f"**{field_label}** - conflicting values detected:")
                    choice = st.radio(
                        f"Choose value for {field_label}",
                        options=[f"{base_engine}: {base_value}", f"Other engine: {other_value}", "Custom"],
                        key=f"choice_{field_label}",
                    )
                    if choice.startswith(base_engine):
                        val = base_value
                    elif choice.startswith("Other engine"):
                        val = other_value
                    else:
                        val = st.text_input(f"Enter custom value for {field_label}", key=f"custom_{field_label}")
                    final_values[field_label] = val
                    if val != base_value:
                        corrections[field_label] = f"{base_value} -> {val}"
                else:
                    # Normal case: show a text input, even if empty (user can fill missing values)
                    val = st.text_input(field_label, value=base_value or "")
                    final_values[field_label] = val
                    if val != base_value:
                        corrections[field_label] = f"{base_value} -> {val}"

            submitted = st.form_submit_button("Save to Excel")

        if submitted:
            # Load Excel and check duplicates
            df = load_or_create_excel()
            invoice_number = final_values.get("Invoice Number", "").strip()

            if is_duplicate_invoice(invoice_number, df):
                st.error(f"Duplicate invoice number detected: {invoice_number}. Entry rejected.")
                log_event(
                    message="Duplicate invoice rejected",
                    extracted_fields=final_values,
                )
            else:
                # Append new row
                record_id, updated_df = append_invoice_record(final_values)
                st.success(f"Invoice saved successfully with Record ID: {record_id}")

                log_event(
                    message="Invoice saved",
                    extracted_fields=final_values,
                    corrections=corrections if corrections else None,
                )

    except Exception as e:
        st.error(f"Error processing invoice: {e}")
        log_event(
            message="Exception occurred while processing invoice",
            exception=e,
        )
    finally:
        # cleanup temp file
        if os.path.exists(temp_path):
            os.remove(temp_path)
else:
    st.info("Please upload an invoice file to begin.")
