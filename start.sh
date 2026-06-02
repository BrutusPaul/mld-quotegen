#!/bin/bash
# MLD QuoteGen — Script de démarrage

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "   MLD QuoteGen — Générateur de présentations"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 n'est pas installé."
    echo "   Téléchargez-le sur https://www.python.org"
    exit 1
fi

# Create virtual env if needed
if [ ! -d "venv" ]; then
    echo "📦 Création de l'environnement virtuel…"
    python3 -m venv venv
fi

# Activate
source venv/bin/activate

# Install dependencies
echo "📥 Installation des dépendances…"
pip install -q -r requirements.txt

echo ""
echo "✅ Prêt ! Ouverture sur http://localhost:5000"
echo "   (Ctrl+C pour arrêter)"
echo ""

# Start Flask
python app.py
