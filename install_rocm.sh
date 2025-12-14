#!/bin/bash
# ROCm Installation für AMD RX 5600 XT auf Ubuntu 24.04
# Automatisches Setup-Skript

set -e  # Bei Fehler abbrechen

echo "════════════════════════════════════════════════════════════════"
echo "  AMD ROCm Installation für KI-Beschleunigung (RX 5600 XT)"
echo "════════════════════════════════════════════════════════════════"
echo ""

# Farbcodes
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Prüfe ob als root ausgeführt
if [ "$EUID" -eq 0 ]; then 
    echo -e "${RED}Bitte NICHT als root ausführen!${NC}"
    echo "Führen Sie aus: ./install_rocm.sh"
    exit 1
fi

# Prüfe Ubuntu Version
echo -e "${YELLOW}[1/7] Prüfe System-Voraussetzungen...${NC}"
OS_VERSION=$(lsb_release -rs)
if [ "$OS_VERSION" != "24.04" ]; then
    echo -e "${RED}Warnung: Dieses Skript wurde für Ubuntu 24.04 getestet!${NC}"
    echo "Ihre Version: $OS_VERSION"
    read -p "Trotzdem fortfahren? (j/n) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Jj]$ ]]; then
        exit 1
    fi
fi

# Prüfe AMD GPU
GPU_INFO=$(lspci | grep -i "VGA.*AMD")
if [ -z "$GPU_INFO" ]; then
    echo -e "${RED}Keine AMD GPU gefunden!${NC}"
    lspci | grep -i vga
    exit 1
fi
echo -e "${GREEN}✓ AMD GPU erkannt:${NC} $GPU_INFO"
echo ""

# System aktualisieren
echo -e "${YELLOW}[2/7] Aktualisiere System...${NC}"
sudo apt update
sudo apt upgrade -y
echo -e "${GREEN}✓ System aktualisiert${NC}"
echo ""

# ROCm-Installer herunterladen
echo -e "${YELLOW}[3/7] Lade ROCm-Installer herunter...${NC}"
cd ~/Downloads
ROCM_DEB="amdgpu-install_6.3.60300-1_all.deb"
if [ ! -f "$ROCM_DEB" ]; then
    wget https://repo.radeon.com/amdgpu-install/6.3/ubuntu/noble/$ROCM_DEB
fi
echo -e "${GREEN}✓ ROCm-Installer heruntergeladen${NC}"
echo ""

# ROCm-Installer installieren
echo -e "${YELLOW}[4/7] Installiere ROCm-Paketquellen...${NC}"
sudo apt install -y ./$ROCM_DEB
echo -e "${GREEN}✓ Paketquellen hinzugefügt${NC}"
echo ""

# Build-Dependencies installieren
echo -e "${YELLOW}[5/7] Installiere Build-Dependencies...${NC}"
sudo apt install -y build-essential cmake git
echo -e "${GREEN}✓ Build-Tools installiert${NC}"
echo ""

# ROCm installieren (nur ML-Pakete, kein Kernel-Treiber)
echo -e "${YELLOW}[6/7] Installiere ROCm (kann 5-10 Minuten dauern)...${NC}"
sudo amdgpu-install --usecase=rocm --no-dkms -y
echo -e "${GREEN}✓ ROCm installiert${NC}"
echo ""

# User zu Gruppen hinzufügen
echo -e "${YELLOW}[7/7] Konfiguriere Benutzerrechte...${NC}"
sudo usermod -a -G render,video $USER
echo -e "${GREEN}✓ User zu render/video Gruppe hinzugefügt${NC}"
echo ""

echo "════════════════════════════════════════════════════════════════"
echo -e "${GREEN}  ROCm Installation abgeschlossen!${NC}"
echo "════════════════════════════════════════════════════════════════"
echo ""
echo -e "${YELLOW}WICHTIG: System muss neu gestartet werden!${NC}"
echo ""
echo "Nach dem Neustart führen Sie aus:"
echo "  ./setup_gpu_python.sh"
echo ""
read -p "Jetzt neu starten? (j/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Jj]$ ]]; then
    sudo reboot
else
    echo -e "${YELLOW}Bitte manuell neu starten: sudo reboot${NC}"
fi
