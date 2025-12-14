#!/bin/bash

echo "🚀 Starte Produkt-Informations-Assistent"
echo "========================================="
echo ""

# Prüfe ob venv existiert
if [ ! -d "backend/venv" ]; then
    echo "❌ Virtuelle Umgebung nicht gefunden!"
    echo "   Bitte führen Sie zuerst setup.sh aus:"
    echo "   ./setup.sh"
    exit 1
fi

# Aktiviere venv
source backend/venv/bin/activate

# Prüfe ob Modell existiert
if [ ! -f "backend/models/*.gguf" ]; then
    echo "⚠️  Warnung: Kein LLM-Modell gefunden!"
    echo "   Das System wird ohne LLM-Zusammenfassungen laufen."
    echo "   Siehe README.md für Download-Anweisungen."
    echo ""
fi

# Starte Server
echo "🌐 Starte Backend-Server auf http://localhost:8000"
echo "   Drücken Sie Ctrl+C zum Beenden"
echo ""

cd backend
python main.py
