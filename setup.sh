#!/bin/bash

echo "🚀 Produkt-Informations-Assistent Setup"
echo "========================================"
echo ""

# Prüfe Python Version
echo "📋 Prüfe Python Version..."
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "   Python Version: $python_version"

# Erstelle virtuelle Umgebung
echo ""
echo "📦 Erstelle virtuelle Umgebung..."
cd backend
python3 -m venv venv

# Aktiviere virtuelle Umgebung
echo "   Aktiviere venv..."
source venv/bin/activate

# Installiere Dependencies
echo ""
echo "📥 Installiere Python-Pakete..."
echo "   (Dies kann einige Minuten dauern...)"
pip install --upgrade pip
pip install -r requirements.txt

# Erstelle notwendige Verzeichnisse
echo ""
echo "📁 Erstelle Verzeichnisstruktur..."
mkdir -p data/chroma_db
mkdir -p models

# Prüfe ob .env existiert
if [ ! -f "../.env" ]; then
    echo ""
    echo "⚙️  Erstelle .env Datei..."
    cp ../.env.example ../.env
    echo "   ✓ .env erstellt (bitte Modellpfad anpassen!)"
else
    echo ""
    echo "⚙️  .env bereits vorhanden"
fi

echo ""
echo "✅ Setup abgeschlossen!"
echo ""
echo "📝 Nächste Schritte:"
echo "   1. LLM-Modell herunterladen (siehe README.md)"
echo "   2. Modellpfad in .env anpassen"
echo "   3. Backend starten: cd backend && source venv/bin/activate && python main.py"
echo ""
echo "📖 Weitere Informationen: README.md"
