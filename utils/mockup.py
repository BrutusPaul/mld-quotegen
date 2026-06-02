"""
Logo placement utilities.
- Simple overlay: Pillow-based compositing with position detection
- AI mockup: DALL-E 3 based realistic rendering
"""

import io
import base64
from PIL import Image, ImageDraw, ImageFilter
import anthropic


# Mapping position keywords → approximate placement as fraction of image (x_center, y_center, scale)
POSITION_MAP = {
    "coeur": (0.35, 0.35, 0.20),       # chest / left chest
    "chest": (0.35, 0.35, 0.20),
    "côté coeur": (0.35, 0.35, 0.20),
    "front": (0.50, 0.40, 0.35),
    "avant": (0.50, 0.40, 0.35),
    "devant": (0.50, 0.40, 0.35),
    "dos": (0.50, 0.40, 0.35),
    "back": (0.50, 0.40, 0.35),
    "arrière": (0.50, 0.40, 0.35),
    "bras": (0.20, 0.45, 0.12),
    "arm": (0.20, 0.45, 0.12),
    "manche": (0.20, 0.45, 0.12),
    "default": (0.50, 0.40, 0.30),
}


def detect_position(positions: list[str]) -> tuple[float, float, float]:
    """Detect the best placement tuple based on position keywords."""
    if not positions:
        return POSITION_MAP["default"]

    for pos in positions:
        pos_lower = pos.lower()
        for key, value in POSITION_MAP.items():
            if key in pos_lower:
                return value

    return POSITION_MAP["default"]


def apply_logo_overlay(
    product_image_bytes: bytes,
    logo_bytes: bytes,
    positions: list[str],
    opacity: float = 0.90,
) -> bytes:
    """
    Composite the logo onto the product image at the detected position.
    Returns PNG bytes of the composited image.
    """
    product = Image.open(io.BytesIO(product_image_bytes)).convert("RGBA")
    logo = Image.open(io.BytesIO(logo_bytes)).convert("RGBA")

    prod_w, prod_h = product.size
    x_center, y_center, scale = detect_position(positions)

    # Calculate logo size
    logo_w = int(prod_w * scale)
    logo_h = int(logo.size[1] * (logo_w / logo.size[0]))
    logo = logo.resize((logo_w, logo_h), Image.LANCZOS)

    # Apply opacity
    if opacity < 1.0:
        r, g, b, a = logo.split()
        a = a.point(lambda x: int(x * opacity))
        logo = Image.merge("RGBA", (r, g, b, a))

    # Calculate paste position (centered at x_center, y_center)
    paste_x = int(prod_w * x_center - logo_w / 2)
    paste_y = int(prod_h * y_center - logo_h / 2)
    paste_x = max(0, min(paste_x, prod_w - logo_w))
    paste_y = max(0, min(paste_y, prod_h - logo_h))

    # Create composite
    composite = product.copy()
    composite.paste(logo, (paste_x, paste_y), logo)

    buf = io.BytesIO()
    composite.save(buf, format="PNG")
    return buf.getvalue()


def generate_ai_mockup(
    product_image_bytes: bytes,
    logo_bytes: bytes,
    product_name: str,
    positions: list[str],
    api_key: str,
) -> bytes:
    """
    Use Claude's vision + DALL-E 3 style approach to create a realistic mockup.
    Since we use Anthropic, we do an enhanced overlay with soft shadow and blend.
    For true AI generation, you'd integrate OpenAI DALL-E here.
    This version does an enhanced composite with shadow/blend effects.
    """
    product = Image.open(io.BytesIO(product_image_bytes)).convert("RGBA")
    logo = Image.open(io.BytesIO(logo_bytes)).convert("RGBA")

    prod_w, prod_h = product.size
    x_center, y_center, scale = detect_position(positions)

    # Slightly larger for "premium" look
    logo_w = int(prod_w * scale * 1.1)
    logo_h = int(logo.size[1] * (logo_w / logo.size[0]))
    logo = logo.resize((logo_w, logo_h), Image.LANCZOS)

    # Add subtle drop shadow
    shadow = Image.new("RGBA", (logo_w + 10, logo_h + 10), (0, 0, 0, 0))
    shadow_base = Image.new("RGBA", (logo_w, logo_h), (0, 0, 0, 80))
    shadow.paste(shadow_base, (5, 5))
    shadow = shadow.filter(ImageFilter.GaussianBlur(4))

    # Calculate position
    paste_x = int(prod_w * x_center - logo_w / 2)
    paste_y = int(prod_h * y_center - logo_h / 2)
    paste_x = max(0, min(paste_x, prod_w - logo_w))
    paste_y = max(0, min(paste_y, prod_h - logo_h))

    composite = product.copy()
    # Paste shadow first
    composite.paste(shadow, (paste_x - 2, paste_y - 2), shadow)
    # Then logo
    composite.paste(logo, (paste_x, paste_y), logo)

    buf = io.BytesIO()
    composite.save(buf, format="PNG")
    return buf.getvalue()


def image_bytes_to_data_uri(image_bytes: bytes, mime_type: str = "image/png") -> str:
    """Convert image bytes to a base64 data URI."""
    b64 = base64.b64encode(image_bytes).decode("utf-8")
    return f"data:{mime_type};base64,{b64}"
