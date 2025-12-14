#!/bin/bash
# Python llama-cpp mit ROCm Support neu installieren
# NACH dem Neustart ausführen!

set -e

echo "════════════════════════════════════════════════════════════════"
echo "  Python llama-cpp-python mit AMD ROCm Support"
echo "════════════════════════════════════════════════════════════════"
echo ""

# Farbcodes
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

# Prüfe ob ROCm installiert ist
echo -e "${YELLOW}[1/5] Prüfe ROCm-Installation...${NC}"
if ! command -v rocm-smi &> /dev/null; then
    echo -e "${RED}rocm-smi nicht gefunden!${NC}"
    echo "Bitte zuerst ./install_rocm.sh ausführen und neu starten!"
    exit 1
fi

echo -e "${GREEN}✓ ROCm gefunden:${NC}"
rocm-smi --showproductname | grep -E "GPU|Card series"
echo ""

# Prüfe ob GPU erkannt wird
echo -e "${YELLOW}[2/5] Prüfe GPU-Zugriff...${NC}"
if ! rocminfo | grep -q "Name.*gfx"; then
    echo -e "${RED}Keine AMD GPU von ROCm erkannt!${NC}"
    echo "Möglicherweise müssen Sie neu starten."
    exit 1
fi
echo -e "${GREEN}✓ GPU von ROCm erkannt${NC}"
rocminfo | grep "Name:" | head -3
echo ""

# Wechsel ins Backend-Verzeichnis
cd "/home/kedcuz/Developing Space/InformationGathering/backend"

# Virtual Environment aktivieren
echo -e "${YELLOW}[3/5] Aktiviere Virtual Environment...${NC}"
source venv/bin/activate
echo -e "${GREEN}✓ venv aktiviert${NC}"
echo ""

# ROCm-Development-Pakete installieren
echo -e "${YELLOW}[4/5] Installiere ROCm-Development-Pakete...${NC}"
sudo apt install -y rocm-dev hipblas-dev rocsparse-dev
echo -e "${GREEN}✓ ROCm-Dev Pakete installiert${NC}"
echo ""

# llama-cpp-python mit ROCm neu installieren
echo -e "${YELLOW}[5/5] Installiere llama-cpp-python mit ROCm (kann 10-15 Min dauern)...${NC}"
pip uninstall llama-cpp-python -y 2>/dev/null || true

echo "Starte Kompilierung mit ROCm/HIP Support..."
CMAKE_ARGS="-DGGML_HIPBLAS=on" pip install llama-cpp-python --force-reinstall --no-cache-dir --verbose

echo ""
echo "════════════════════════════════════════════════════════════════"
echo -e "${GREEN}  llama-cpp-python mit ROCm erfolgreich installiert!${NC}"
echo "════════════════════════════════════════════════════════════════"
echo ""
echo -e "${YELLOW}Testen Sie die Installation:${NC}"
echo "  cd backend"
echo "  source venv/bin/activate"
echo "  python -c 'from llama_cpp import Llama; print(\"✓ Import erfolgreich\")'"
echo ""
echo -e "${YELLOW}Server starten:${NC}"
echo "  python main.py"
echo ""
echo "Achten Sie auf die Log-Meldung:"
echo "  'INFO:rag_pipeline:🚀 GPU-Beschleunigung aktiv: 35 Layers auf AMD GPU'"
echo ""
