# AMD GPU Setup - Kurzanleitung

## 🚀 Installation in 2 Schritten

### **Schritt 1: ROCm installieren**
```bash
cd "/home/kedcuz/Developing Space/InformationGathering"
./install_rocm.sh
```
- Installiert AMD ROCm 6.3
- Konfiguriert GPU-Zugriff
- **System wird automatisch neu gestartet!**

### **Schritt 2: Nach Neustart - Python GPU-Support**
```bash
cd "/home/kedcuz/Developing Space/InformationGathering"
./setup_gpu_python.sh
```
- Installiert llama-cpp-python mit ROCm
- Dauert 10-15 Minuten (kompiliert)
- Danach ist GPU-Support aktiv!

---

## ✅ Installation testen

### ROCm prüfen:
```bash
rocm-smi
```
Sollte zeigen:
```
GPU  Temp   AvgPwr  SCLK    MCLK
 0   45°C   20W     1820MHz 1750MHz
```

### Server mit GPU starten:
```bash
cd backend
source venv/bin/activate
pkill -9 -f "python main.py"
python main.py
```

**Erfolgreiche Log-Meldungen:**
```
INFO:rag_pipeline:GPU-Modus: Aktiviert, GPU Layers: 35
INFO:rag_pipeline:✅ LLM-Modell erfolgreich geladen
INFO:rag_pipeline:🚀 GPU-Beschleunigung aktiv: 35 Layers auf AMD GPU
```

### GPU-Auslastung live überwachen:
```bash
watch -n 1 rocm-smi
```
Während Textgenerierung → GPU Usage ~95%, Temp steigt

---

## ⚙️ GPU-Einstellungen anpassen

Datei: `backend/.env`

```bash
USE_GPU=true          # GPU aktivieren/deaktivieren
GPU_LAYERS=35         # Anzahl Layer auf GPU
```

**GPU_LAYERS Empfehlungen für RX 5600 XT (6GB VRAM):**
- `35` = Mistral-7B Q4 komplett auf GPU ✅ **(empfohlen)**
- `30` = Mistral-7B Q5 (höhere Qualität)
- `25` = LLaMA-13B Q4 (größeres Modell)
- `0`  = Nur CPU (falls Probleme)

---

## 🔧 Problemlösung

### GPU wird nicht erkannt:
```bash
# Prüfen ob GPU von ROCm gesehen wird
rocminfo | grep "Name:"

# User-Gruppen prüfen
groups | grep -E "render|video"
```

Wenn `render` oder `video` fehlt:
```bash
sudo usermod -a -G render,video $USER
# Neu einloggen oder neu starten
```

### llama-cpp Build-Fehler:
```bash
# Dependencies installieren
sudo apt install -y build-essential cmake git rocm-dev hipblas-dev

# Nochmal versuchen
cd backend
source venv/bin/activate
CMAKE_ARGS="-DGGML_HIPBLAS=on" pip install llama-cpp-python --force-reinstall --no-cache-dir
```

### Nur CPU wird genutzt:
```bash
# config.py prüfen
cd backend
source venv/bin/activate
python -c "from config import USE_GPU, GPU_LAYERS; print(f'GPU: {USE_GPU}, Layers: {GPU_LAYERS}')"
```

Sollte zeigen: `GPU: True, Layers: 35`

---

## 📊 Performance-Vergleich

| Modus | Tokens/Sekunde | Zeit für 500 Tokens |
|-------|---------------|---------------------|
| CPU-only | ~5-8 | ~80 Sekunden |
| **GPU (RX 5600 XT)** | **~25-40** | **~15 Sekunden** |

**→ ~5x schneller mit GPU!** 🚀

---

## 📝 Was wurde konfiguriert?

✅ `backend/config.py` - USE_GPU und GPU_LAYERS Variablen hinzugefügt
✅ `backend/rag_pipeline.py` - GPU-Unterstützung im LLM-Loader
✅ `backend/.env` - GPU-Einstellungen (USE_GPU=true, GPU_LAYERS=35)

Keine Änderungen am Frontend oder der API notwendig!
