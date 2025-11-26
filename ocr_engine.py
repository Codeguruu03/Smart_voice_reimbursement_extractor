# ocr_engine.py
import os
from typing import List

import pytesseract
from pdf2image import convert_from_path
from PIL import Image

# ----------------------------------------------------------
# 🔥 ADD YOUR TESSERACT PATH HERE (RIGHT AFTER IMPORTS)
# ----------------------------------------------------------
# Replace this path ONLY if your Tesseract is installed elsewhere
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
# ----------------------------------------------------------


def file_to_images(file_path: str) -> List[Image.Image]:
    """
    Convert an input file (PDF/JPG/PNG) to a list of Pillow Image objects.
    Supports multi-page PDFs.
    """
    ext = os.path.splitext(file_path)[1].lower()

    if ext == ".pdf":
        # Convert all pages to images
        images = convert_from_path(file_path, dpi=300)
        return images
    elif ext in [".jpg", ".jpeg", ".png"]:
        img = Image.open(file_path)
        return [img]
    else:
        raise ValueError(f"Unsupported file type: {ext}")


def _ocr_tesseract(images: List[Image.Image], psm: int = 3) -> str:
    """
    Run Tesseract OCR on a list of images with a given page segmentation mode (psm).
    This function is the base for our two 'engines'.
    """
    full_text = []
    config = f"--psm {psm}"  # different PSM gives different behaviour
    for img in images:
        text = pytesseract.image_to_string(img, config=config)
        full_text.append(text)
    return "\n".join(full_text)


def ocr_tess_mode1(images: List[Image.Image]) -> str:
    """
    Tesseract OCR - Mode 1
    Uses psm=3 (Fully automatic page segmentation).
    """
    return _ocr_tesseract(images, psm=3)


def ocr_tess_mode2(images: List[Image.Image]) -> str:
    """
    Tesseract OCR - Mode 2
    Uses psm=6 (Assume a single uniform block of text).
    Often gives slightly different (sometimes better) results
    for invoices and receipts.
    """
    return _ocr_tesseract(images, psm=6)
