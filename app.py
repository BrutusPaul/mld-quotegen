"""
MLD QuoteGen — Flask web application
Generates visual product presentations from Odoo quotes + supplier sheets
"""

import os
import uuid
import base64
import logging
from datetime import datetime
from pathlib import Path
from flask import Flask, render_template, request, redirect, url_for, send_file, session

from utils.pdf_parser import (
    extract_text_from_pdf,
    extract_images_from_pdf,
    get_largest_image,
    image_to_base64,
    save_image,
)
from utils.quote_parser import parse_quote_with_claude
from utils.mockup import (
    apply_logo_overlay,
    generate_ai_mockup,
    image_bytes_to_data_uri,
)

# ── Flask setup ──────────────────────────────────────────────────────────────

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "mld-quotegen-dev-secret-2026")

BASE_DIR = Path(__file__).parent
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "outputs"

UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50 MB
app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH

ALLOWED_PDF = {"pdf"}
ALLOWED_IMG = {"png", "jpg", "jpeg", "webp", "svg"}
ALLOWED_SHEET = {"pdf", "png", "jpg", "jpeg", "webp"}


def allowed(filename: str, extensions: set) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in extensions


def save_upload(file, suffix: str = "") -> Path:
    """Save an uploaded file with a unique name and return its path."""
    ext = file.filename.rsplit(".", 1)[-1].lower()
    unique_name = f"{uuid.uuid4().hex}{suffix}.{ext}"
    dest = UPLOAD_DIR / unique_name
    file.save(dest)
    return dest


# ── Routes ───────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html",
                           error=request.args.get("error"),
                           api_key=session.get("api_key", ""),
                           client_name=session.get("client_name", ""))


@app.route("/generate", methods=["POST"])
def generate():
    # ── 1. Collect form inputs ──
    api_key = request.form.get("api_key", "").strip()
    client_name = request.form.get("client_name", "").strip() or "Client"
    mockup_mode = request.form.get("mockup_mode", "simple")
    output_format = request.form.get("output_format", "html")

    if not api_key:
        return redirect(url_for("index", error="Clé API manquante."))

    # Remember settings (not the api key in production!)
    session["client_name"] = client_name

    # ── 2. Save uploaded files ──
    quote_file = request.files.get("quote_pdf")
    if not quote_file or not quote_file.filename or not allowed(quote_file.filename, ALLOWED_PDF):
        return redirect(url_for("index", error="Veuillez uploader le PDF du devis Odoo."))

    quote_path = save_upload(quote_file, "_quote")

    supplier_files = request.files.getlist("supplier_sheets")
    supplier_paths = []
    for sf in supplier_files:
        if sf and sf.filename and allowed(sf.filename, ALLOWED_SHEET):
            supplier_paths.append(save_upload(sf, "_sheet"))

    logo_file = request.files.get("client_logo")
    logo_path = None
    if logo_file and logo_file.filename and allowed(logo_file.filename, ALLOWED_IMG):
        logo_path = save_upload(logo_file, "_logo")

    try:
        # ── 3. Extract quote text ──
        log.info("Extracting quote text from %s", quote_path)
        quote_text = extract_text_from_pdf(str(quote_path))
        if not quote_text:
            return redirect(url_for("index", error="Impossible d'extraire le texte du devis. PDF corrompu ou scanné ?"))

        # ── 4. Parse quote with Claude ──
        log.info("Parsing quote with Claude API…")
        parsed = parse_quote_with_claude(quote_text, api_key)
        products = parsed.get("products", [])

        if not products:
            return redirect(url_for("index", error="Aucun produit trouvé dans le devis. Vérifiez le format du PDF."))

        # ── 5. Load logo bytes ──
        logo_bytes = None
        client_logo_b64 = None
        if logo_path and logo_path.exists():
            logo_bytes = logo_path.read_bytes()
            client_logo_b64 = base64.b64encode(logo_bytes).decode("utf-8")

        # ── 6. Process each product ──
        for i, product in enumerate(products):
            product["image_b64"] = None
            product["has_logo"] = False

            # Match to supplier sheet by index
            if i < len(supplier_paths):
                sheet_path = supplier_paths[i]
                sheet_ext = str(sheet_path).rsplit(".", 1)[-1].lower()
                log.info("Processing supplier sheet %d: %s", i+1, sheet_path)

                # Direct image file — use it as-is
                if sheet_ext in {"png", "jpg", "jpeg", "webp"}:
                    from PIL import Image as PILImage
                    import io as _io
                    pil_img = PILImage.open(str(sheet_path)).convert("RGBA")
                    buf = _io.BytesIO()
                    pil_img.save(buf, format="PNG")
                    product_img_bytes = buf.getvalue()
                    best = {"data": product_img_bytes}
                else:
                    images = extract_images_from_pdf(str(sheet_path), min_size=80)
                    best = get_largest_image(images)

                if best:
                    product_img_bytes = best["data"]

                    # Apply logo if available
                    if logo_bytes:
                        positions = []
                        if product.get("marking") and product["marking"].get("positions"):
                            positions = product["marking"]["positions"]

                        try:
                            if mockup_mode == "ai":
                                composited = generate_ai_mockup(
                                    product_img_bytes,
                                    logo_bytes,
                                    product.get("name", ""),
                                    positions,
                                    api_key,
                                )
                            else:
                                composited = apply_logo_overlay(
                                    product_img_bytes,
                                    logo_bytes,
                                    positions,
                                )
                            product["image_b64"] = base64.b64encode(composited).decode("utf-8")
                            product["has_logo"] = True
                        except Exception as e:
                            log.warning("Logo placement failed for product %d: %s", i+1, e)
                            product["image_b64"] = base64.b64encode(product_img_bytes).decode("utf-8")
                    else:
                        product["image_b64"] = base64.b64encode(product_img_bytes).decode("utf-8")

            # Ensure marking is a dict
            if not isinstance(product.get("marking"), dict):
                product["marking"] = None

        # ── 7. Compute totals ──
        grand_total = sum(
            p.get("total_price") or (p.get("unit_price", 0) * p.get("quantity", 0))
            for p in products
            if p.get("total_price") or p.get("unit_price")
        )
        total_units = sum(p.get("quantity", 0) for p in products)

        # ── 8. Render presentation ──
        rendered_html = render_template(
            "presentation.html",
            client_name=client_name,
            client_logo_b64=client_logo_b64,
            products=products,
            grand_total=grand_total,
            total_units=total_units,
            date=datetime.now().strftime("%d/%m/%Y"),
        )

        # Always return HTML (use browser Print → Save as PDF for PDF export)
        return rendered_html, 200, {"Content-Type": "text/html; charset=utf-8"}

    except Exception as e:
        log.exception("Generation failed: %s", e)
        return redirect(url_for("index", error=f"Erreur lors de la génération : {str(e)[:200]}"))
    finally:
        # Clean up uploads
        for p in [quote_path] + supplier_paths + ([logo_path] if logo_path else []):
            try:
                if p and Path(p).exists():
                    Path(p).unlink()
            except Exception:
                pass


# ── Dev server ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_ENV") != "production"
    print(f"\n🚀 MLD QuoteGen démarré sur http://localhost:{port}\n")
    app.run(debug=debug, host="0.0.0.0", port=port)
