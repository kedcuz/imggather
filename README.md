# Produkt-Informations-Assistent mit RAG

Ein intelligentes System zur automatischen Suche, Sammlung und Zusammenfassung von Produktinformationen aus dem Web unter Verwendung von RAG (Retrieval-Augmented Generation) und einem lokalen LLM.

## 🎯 Funktionen

- **Web-Scraping**: Automatische Suche nach Produktinformationen über DuckDuckGo
- **RAG-System**: Speicherung und Abruf von Informationen mit ChromaDB Vektordatenbank
- **Lokales LLM**: Zusammenfassung mit LLaMA-Modell (llama-cpp-python)
- **Kontinuierliche Verbesserung**: Das System sammelt immer mehr Informationen und verbessert seine Antworten
- **Web-Interface**: Einfache Bedienung über Browser

## 📋 Systemanforderungen

- Ubuntu/Linux
- Python 3.9+
- Mindestens 8 GB RAM (für LLM)
- ~5 GB freier Festplattenspeicher (für Modell und Daten)

## 🚀 Installation

### 1. Dependencies installieren

```bash
cd backend
pip install -r requirements.txt
```

**Hinweis**: Die Installation von `llama-cpp-python` kann einige Minuten dauern, da es kompiliert werden muss.

### 2. LLM-Modell herunterladen

Sie benötigen ein GGUF-Format Modell. Empfohlene Modelle:

**Option 1: LLaMA 2 7B Chat (empfohlen für Anfang)**
```bash
mkdir -p models
cd models
# Modell herunterladen (ca. 4 GB)
wget https://huggingface.co/TheBloke/Llama-2-7B-Chat-GGUF/resolve/main/llama-2-7b-chat.Q4_K_M.gguf
cd ..
```

**Option 2: Mistral 7B Instruct (bessere Qualität)**
```bash
mkdir -p models
cd models
wget https://huggingface.co/TheBloke/Mistral-7B-Instruct-v0.2-GGUF/resolve/main/mistral-7b-instruct-v0.2.Q4_K_M.gguf
cd ..
```

**Option 3: Kleineres Modell für schwächere Hardware**
```bash
mkdir -p models
cd models
wget https://huggingface.co/TheBloke/TinyLlama-1.1B-Chat-v1.0-GGUF/resolve/main/tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf
cd ..
```

### 3. Umgebungsvariablen konfigurieren

```bash
cp .env.example .env
nano .env
```

Passen Sie den Pfad zum Modell an:
```
LLM_MODEL_PATH=./backend/models/llama-2-7b-chat.Q4_K_M.gguf
```

## 🏃 Starten

### Backend starten

```bash
cd backend
python main.py
```

Die API läuft nun auf `http://localhost:8000`

### Frontend öffnen

Öffnen Sie Ihren Browser und navigieren Sie zu:
```
http://localhost:8000
```

## 📖 Verwendung

1. Geben Sie einen Produktnamen ein (z.B. "iPhone 15 Pro", "ThinkPad X1 Carbon")
2. Klicken Sie auf "Suchen"
3. Das System wird:
   - Online nach Informationen suchen
   - Diese in der Vektordatenbank speichern
   - Mit dem LLM eine Zusammenfassung erstellen
4. Bei wiederholten Suchen nach ähnlichen Produkten werden frühere Informationen berücksichtigt (RAG)

## 🏗️ Architektur

```
┌─────────────┐
│  Frontend   │ (HTML/JS)
└──────┬──────┘
       │
       ▼
┌─────────────┐
│   FastAPI   │ (main.py)
└──────┬──────┘
       │
       ▼
┌─────────────────────────────┐
│      RAG Pipeline           │
│  ┌────────────────────────┐ │
│  │  1. Web Scraper        │ │
│  │     (scraper.py)       │ │
│  └────────┬───────────────┘ │
│           ▼                 │
│  ┌────────────────────────┐ │
│  │  2. Vector Store       │ │
│  │     (ChromaDB)         │ │
│  │  - Embeddings          │ │
│  │  - Retrieval           │ │
│  └────────┬───────────────┘ │
│           ▼                 │
│  ┌────────────────────────┐ │
│  │  3. LLM Generation     │ │
│  │     (LLaMA via         │ │
│  │      llama-cpp-python) │ │
│  └────────────────────────┘ │
└─────────────────────────────┘
```

## 🔧 Konfiguration

Alle Einstellungen befinden sich in `backend/config.py`:

- `EMBEDDING_MODEL`: Modell für Embeddings
- `LLM_CONTEXT_SIZE`: Kontextgröße des LLM
- `LLM_MAX_TOKENS`: Maximale Tokens in Antwort
- `TOP_K_RESULTS`: Anzahl der abgerufenen Dokumente aus Vektordatenbank

## 📊 API-Endpunkte

### `POST /process-product`
Verarbeitet eine Produktanfrage

**Request:**
```json
{
  "product_name": "iPhone 15 Pro"
}
```

**Response:**
```json
{
  "summary": "Detaillierte Zusammenfassung..."
}
```

### `GET /stats`
Gibt Statistiken über die Vektordatenbank zurück

**Response:**
```json
{
  "total_documents": 150,
  "collection_name": "product_information",
  "embedding_model": "sentence-transformers/all-MiniLM-L6-v2"
}
```

## 🔄 Wie RAG funktioniert

1. **Erste Suche**: System sucht online, speichert Informationen in Vektordatenbank
2. **Folgesuchen**: 
   - System findet ähnliche frühere Informationen in Vektordatenbank
   - Kombiniert alte + neue Informationen
   - LLM erstellt umfassendere Zusammenfassung
3. **Kontinuierliche Verbesserung**: Mit jeder Suche wächst die Wissensbasis

## 🐛 Troubleshooting

### LLM-Modell nicht gefunden
```
Bitte laden Sie ein GGUF-Modell herunter...
```
→ Laden Sie ein Modell herunter und passen Sie den Pfad in `.env` an

### Out of Memory (OOM)
→ Verwenden Sie ein kleineres Modell (z.B. TinyLlama) oder reduzieren Sie `LLM_CONTEXT_SIZE`

### Scraping schlägt fehl
→ Einige Websites blockieren Scraping. Das System verwendet DuckDuckGo als Alternative

### ChromaDB Fehler
```bash
rm -rf backend/data/chroma_db
```
→ Löscht die Datenbank und startet neu

## 📝 Erweiterte Nutzung

### Mit GPU beschleunigen (NVIDIA)

```bash
# Installiere llama-cpp-python mit CUDA
CMAKE_ARGS="-DLLAMA_CUBLAS=on" pip install llama-cpp-python --force-reinstall --no-cache-dir
```

In `config.py` ändern:
```python
# n_gpu_layers auf höheren Wert setzen (z.B. 35 für 7B Modell)
```

### Eigene Prompts anpassen

Bearbeiten Sie `SUMMARY_PROMPT_TEMPLATE` in `config.py` für spezifische Ausgabeformate.

## 🤝 Mitwirken

Das Projekt ist offen für Verbesserungen! Bereiche für Erweiterungen:

- Mehr Datenquellen (APIs, spezialisierte Seiten)
- Bessere Prompt-Engineering
- Multilingual Support
- Caching und Performance-Optimierung

## 📜 Lizenz

MIT License - frei verwendbar für private und kommerzielle Projekte.

## ⚠️ Hinweise

- Respektieren Sie die robots.txt der Websites
- Verwenden Sie das System verantwortungsvoll
- Die Qualität hängt vom gewählten LLM-Modell ab
- Größere Modelle = bessere Ergebnisse, aber mehr Ressourcen
