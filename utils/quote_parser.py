"""
Parse Odoo quote PDF text using Claude API.
Returns structured product data ready for presentation generation.
"""

import json
import anthropic


PARSE_SYSTEM_PROMPT = """Tu es un assistant spécialisé dans l'analyse de devis pour une société de goodies/produits promotionnels (MLD Product Media).

Tu reçois le texte brut d'un devis exporté depuis Odoo. Tu dois extraire les informations clés de chaque ligne de produit et les retourner en JSON structuré.

Pour chaque produit, extrait :
- name : nom du produit (ex: "T-Shirt Imperial", "Sweat Capuche Snake")
- quantity : quantité (nombre entier)
- unit_price : prix unitaire HTVA (float, ex: 11.50)
- total_price : total HTVA pour ce produit (float)
- color : couleur(s) du produit
- sizes : répartition des tailles si disponible (ex: "XS=5, S=3, M=7, L=5")
- marking : objet avec les infos de personnalisation :
  - technique : méthode d'impression (ex: "sérigraphie", "broderie", "impression numérique", "transfert")
  - nb_colors : nombre de couleurs de marquage (int)
  - positions : liste des positions (ex: ["côté coeur", "dos"])
  - zone_sizes : dimensions des zones de marquage (ex: "280x420mm")
- description : description courte du produit (1-2 phrases)
- delivery_days : délai de livraison si mentionné

Retourne UNIQUEMENT un JSON valide avec une clé "products" contenant la liste.
Si une info n'est pas disponible, utilise null.

Exemple de sortie :
{
  "products": [
    {
      "name": "T-Shirt Imperial",
      "quantity": 20,
      "unit_price": 11.50,
      "total_price": 230.00,
      "color": "Blanc Chiné",
      "sizes": "XS=5, S=3, M=7, L=5",
      "marking": {
        "technique": "sérigraphie",
        "nb_colors": 1,
        "positions": ["côté coeur"],
        "zone_sizes": "280x420mm"
      },
      "description": "T-shirt col rond, 100% coton semi-peigné ringspun jersey 190 gsm.",
      "delivery_days": "5-7 jours ouvrés après approbation du BAT"
    }
  ]
}
"""


def parse_quote_with_claude(quote_text: str, api_key: str) -> dict:
    """
    Send quote text to Claude and get structured product data.
    Returns dict with "products" list.
    """
    client = anthropic.Anthropic(api_key=api_key)

    message = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=4096,
        system=PARSE_SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": f"Voici le texte du devis à analyser :\n\n{quote_text}"
            }
        ]
    )

    response_text = message.content[0].text.strip()

    # Strip markdown code blocks if present
    if response_text.startswith("```"):
        lines = response_text.split("\n")
        response_text = "\n".join(lines[1:-1])

    return json.loads(response_text)


def parse_supplier_sheet_with_claude(sheet_text: str, api_key: str) -> dict:
    """
    Parse a supplier product sheet to extract print zones and specs.
    """
    client = anthropic.Anthropic(api_key=api_key)

    system = """Tu analyses une fiche produit fournisseur de goodies promotionnels.
Extrait les informations suivantes en JSON :
- product_name : nom du produit
- reference : référence article
- material : matière principale
- weight_gsm : grammage si textile (int ou null)
- available_colors : liste des couleurs disponibles
- print_positions : liste des positions d'impression disponibles avec leurs techniques et dimensions
  Format: [{"position": "FRONT", "techniques": ["Sérigraphie", "Broderie"], "max_colors": 8, "zone_mm": null}]

Retourne UNIQUEMENT du JSON valide."""

    message = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=1024,
        system=system,
        messages=[
            {
                "role": "user",
                "content": f"Fiche produit :\n\n{sheet_text}"
            }
        ]
    )

    response_text = message.content[0].text.strip()
    if response_text.startswith("```"):
        lines = response_text.split("\n")
        response_text = "\n".join(lines[1:-1])

    try:
        return json.loads(response_text)
    except Exception:
        return {}
