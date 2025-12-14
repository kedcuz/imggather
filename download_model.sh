#!/bin/bash
# Schnellstart-Skript zum Herunterladen eines LLM-Modells

echo "📥 LLM-Modell Download-Helfer"
echo "=============================="
echo ""
echo "Wählen Sie ein Modell:"
echo "1) LLaMA 2 7B Chat (empfohlen, ~4 GB)"
echo "2) Mistral 7B Instruct (bessere Qualität, ~4 GB)"
echo "3) TinyLlama 1.1B (für schwache Hardware, ~700 MB)"
echo ""
read -p "Ihre Wahl (1-3): " choice

cd "$(dirname "$0")/backend"
mkdir -p models

case $choice in
    1)
        echo ""
        echo "📥 Lade LLaMA 2 7B Chat herunter..."
        wget -P models https://huggingface.co/TheBloke/Llama-2-7B-Chat-GGUF/resolve/main/llama-2-7b-chat.Q4_K_M.gguf
        MODEL_FILE="llama-2-7b-chat.Q4_K_M.gguf"
        ;;
    2)
        echo ""
        echo "📥 Lade Mistral 7B Instruct herunter..."
        wget -P models https://huggingface.co/TheBloke/Mistral-7B-Instruct-v0.2-GGUF/resolve/main/mistral-7b-instruct-v0.2.Q4_K_M.gguf
        MODEL_FILE="mistral-7b-instruct-v0.2.Q4_K_M.gguf"
        ;;
    3)
        echo ""
        echo "📥 Lade TinyLlama 1.1B herunter..."
        wget -P models https://huggingface.co/TheBloke/TinyLlama-1.1B-Chat-v1.0-GGUF/resolve/main/tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf
        MODEL_FILE="tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf"
        ;;
    *)
        echo "❌ Ungültige Auswahl!"
        exit 1
        ;;
esac

if [ -f "models/$MODEL_FILE" ]; then
    echo ""
    echo "✅ Modell erfolgreich heruntergeladen!"
    echo ""
    echo "📝 Aktualisiere .env Datei..."
    cd ..
    sed -i "s|LLM_MODEL_PATH=.*|LLM_MODEL_PATH=./backend/models/$MODEL_FILE|" .env
    echo "✅ .env aktualisiert!"
    echo ""
    echo "🚀 Sie können jetzt das System starten:"
    echo "   ./start.sh"
else
    echo ""
    echo "❌ Download fehlgeschlagen. Bitte manuell herunterladen."
fi
