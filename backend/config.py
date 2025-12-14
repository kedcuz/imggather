"""
Konfigurationsdatei für das Information Gathering System
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Lade Umgebungsvariablen
load_dotenv()

# Basis-Pfade
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"
CHROMA_DB_DIR = DATA_DIR / "chroma_db"

# Erstelle Verzeichnisse falls nicht vorhanden
DATA_DIR.mkdir(exist_ok=True)
MODELS_DIR.mkdir(exist_ok=True)
CHROMA_DB_DIR.mkdir(exist_ok=True)
(DATA_DIR / "pdfs").mkdir(exist_ok=True)  # Für heruntergeladene PDFs

# Google Custom Search API (optional - für bessere Suchergebnisse)
# Hole dir einen kostenlosen API Key: https://developers.google.com/custom-search/v1/overview
# Erstelle eine Custom Search Engine: https://programmablesearchengine.google.com/
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")  # Dein Google API Key
GOOGLE_CSE_ID = os.getenv("GOOGLE_CSE_ID", "")    # Deine Custom Search Engine ID
USE_GOOGLE_SEARCH = bool(GOOGLE_API_KEY and GOOGLE_CSE_ID)  # Aktiviert wenn beide gesetzt sind

# Web-Scraping Einstellungen
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
REQUEST_TIMEOUT = 10
MAX_RESULTS_PER_SEARCH = 5
ENABLE_PDF_SEARCH = os.getenv("ENABLE_PDF_SEARCH", "true").lower() == "true"  # PDF-Suche via .env steuerbar
MAX_PDF_SIZE_MB = 10  # Maximale PDF-Größe in MB

# RAG Einstellungen
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
CHROMA_COLLECTION_NAME = "product_information"
TOP_K_RESULTS = 8  # Erhöht für bessere PDF-Integration (mehr Kontext)

# LLM Einstellungen
# Provider: 'local' (GGUF-Modell) oder 'gemini' (Google Gemini API)
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "local")  # 'local' oder 'gemini'

# Lokales GGUF-Modell (llama.cpp)
LLM_MODEL_PATH = os.getenv("LLM_MODEL_PATH", str(MODELS_DIR / "llama-2-7b-chat.Q4_K_M.gguf"))
if not os.path.isabs(LLM_MODEL_PATH):
    LLM_MODEL_PATH = str(BASE_DIR / LLM_MODEL_PATH.replace("./backend/", ""))
LLM_CONTEXT_SIZE = 4096  # Erhöht für längere Prompts
LLM_MAX_TOKENS = 512
LLM_TEMPERATURE = 0.7
LLM_TOP_P = 0.95

# Google Gemini API
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")  # Dein Google AI Studio API Key
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash-exp")  # oder gemini-1.5-pro

# GPU Einstellungen (AMD ROCm)
USE_GPU = os.getenv("USE_GPU", "true").lower() == "true"  # GPU-Nutzung aktivieren
GPU_LAYERS = int(os.getenv("GPU_LAYERS", "35"))  # Anzahl der Layer auf GPU (0-35 für Mistral-7B)
# GPU_LAYERS: 0 = nur CPU, 35 = volles Modell auf GPU, 20 = hybrid

# Prompts
SUMMARY_PROMPT_TEMPLATE = """Du bist ein hilfreicher Assistent, der Produktinformationen zusammenfasst.

Kontext aus früheren Suchen:
{context}

Neue Informationen:
{new_info}

Produktname: {product_name}

Erstelle eine umfassende, strukturierte Zusammenfassung mit folgenden Punkten:
- Hauptmerkmale und Spezifikationen
- Preisinformationen (falls verfügbar)
- Vor- und Nachteile
- Kundenbewertungen (falls verfügbar)

Zusammenfassung:"""
