"""
PDF parsing utilities:
- Extract text from Odoo quote PDFs
- Extract images from supplier product sheet PDFs
"""

import io
import base64
import pdfplumber
import fitz  # PyMuPDF
from PIL import Image


def extract_text_from_pdf(pdf_path: str) -> str:
    """Extract all text from a PDF file."""
    text = ""
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n\n"
    return text.strip()


def extract_images_from_pdf(pdf_path: str, min_size: int = 50) -> list[dict]:
    """
    Extract images from a PDF file.
    Returns list of {"index": int, "data": bytes, "width": int, "height": int}
    Filters out tiny images (logos, icons) by default.
    """
    images = []
    doc = fitz.open(pdf_path)

    for page_num in range(len(doc)):
        page = doc[page_num]
        image_list = page.get_images(full=True)

        for img_index, img in enumerate(image_list):
            xref = img[0]
            base_image = doc.extract_image(xref)
            image_bytes = base_image["image"]
            image_ext = base_image["ext"]

            try:
                pil_img = Image.open(io.BytesIO(image_bytes))
                w, h = pil_img.size
                if w < min_size or h < min_size:
                    continue

                # Convert to PNG for consistency
                buf = io.BytesIO()
                pil_img.convert("RGBA").save(buf, format="PNG")
                images.append({
                    "index": len(images),
                    "page": page_num,
                    "data": buf.getvalue(),
                    "width": w,
                    "height": h,
                    "ext": image_ext,
                })
            except Exception:
                continue

    doc.close()
    return images


def get_largest_image(images: list[dict]) -> dict | None:
    """Return the largest image by pixel area from a list."""
    if not images:
        return None
    return max(images, key=lambda img: img["width"] * img["height"])


def image_to_base64(image_data: bytes) -> str:
    """Convert raw image bytes to a base64 data URI."""
    return base64.b64encode(image_data).decode("utf-8")


def save_image(image_data: bytes, output_path: str) -> None:
    """Save raw image bytes to a file."""
    with open(output_path, "wb") as f:
        f.write(image_data)
