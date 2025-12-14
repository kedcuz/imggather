# 📄 PDF-Suche und -Verarbeitung

## Überblick

Das System kann jetzt automatisch nach Hersteller-PDFs (Datenblätter, Handbücher, technische Dokumentationen) suchen und deren Inhalt extrahieren und in den RAG-Prozess einbinden.

## Funktionsweise

### 1. **Automatische PDF-Suche**
Bei der Webshop-Text-Generierung sucht das System automatisch nach relevanten PDFs:

- **Datenblätter** (Datasheets)
- **Handbücher** (Manuals)
- **Technische Spezifikationen** (Specifications)
- **Hersteller-Dokumentationen**

### 2. **PDF-Download und -Verarbeitung**
Gefundene PDFs werden:
- Heruntergeladen (max. 10MB pro PDF)
- Im Ordner `backend/data/pdfs/` gespeichert (Cache)
- Mit zwei verschiedenen Methoden analysiert:
  - **pdfplumber**: Extrahiert Text inkl. Tabellen (bessere Qualität)
  - **PyPDF2**: Fallback-Methode wenn pdfplumber fehlschlägt

### 3. **Integration in RAG**
Der extrahierte PDF-Text wird:
- In ChromaDB als Vektoren gespeichert
- Bei der LLM-Generierung als Kontext verwendet
- Höher gewichtet als normale Web-Inhalte

## Konfiguration

### Aktivierung/Deaktivierung

In `backend/config.py`:

```python
ENABLE_PDF_SEARCH = True  # PDF-Suche aktivieren
MAX_PDF_SIZE_MB = 10      # Maximale PDF-Größe
```

### Voraussetzungen

1. **Google Custom Search API** muss konfiguriert sein (siehe `GOOGLE_API_SETUP.md`)
2. **Python-Bibliotheken** müssen installiert sein:
   ```bash
   pip install pypdf2==3.0.1 pdfplumber==0.10.3
   ```

## Verwendung

### Automatisch bei Text-Generierung

Die PDF-Suche läuft **automatisch** wenn:
- `ENABLE_PDF_SEARCH = True`
- `USE_GOOGLE_SEARCH = True`
- Google API Keys konfiguriert sind

Beispiel:
```
Produktname: "Crucial 48GB DDR5 5600 SO-DIMM"
```

Das System sucht dann nach:
- ✅ `Crucial 48GB DDR5 5600 filetype:pdf datasheet`
- ✅ `Crucial 48GB DDR5 5600 filetype:pdf manual`
- ✅ `Crucial 48GB DDR5 5600 filetype:pdf datenblatt`

### API-Endpunkt (direkt)

```python
from scraper import scraper

# Suche nach PDFs
pdf_urls = await scraper.search_pdfs_with_google("iPhone 15 Pro")

# Verarbeite PDFs
from pdf_processor import PDFProcessor
processor = PDFProcessor()
results = await processor.process_multiple_pdfs(pdf_urls)
```

## Vorteile

### 🎯 Präzisere Informationen
- Hersteller-Daten sind akkurat und offiziell
- Technische Spezifikationen aus erster Hand

### 📊 Bessere Strukturierung
- Tabellen aus PDFs werden extrahiert
- Technische Daten klar erkennbar

### 💾 Intelligentes Caching
- PDFs werden nur einmal heruntergeladen
- Schnellere Verarbeitung bei wiederholten Anfragen

### 🌐 Mehrsprachig
- Sucht nach deutschen UND englischen PDFs
- Übersetzt technische Begriffe automatisch

## Beispiel-Output

### Ohne PDF:
```
Produkttext basiert nur auf Web-Scraping
→ Ungenaue technische Daten
→ Werbe-Texte von Shops
```

### Mit PDF:
```
Produkttext enthält:
✅ Offizielle Herstellerdaten
✅ Genaue technische Spezifikationen
✅ Normkonforme Bezeichnungen
✅ Tabellen mit allen Details
```

## Logging

Im Server-Log sehen Sie:

```
INFO:scraper:PDF-Suche: 3 PDFs für 'Crucial 48GB DDR5' gefunden
INFO:pdf_processor:PDF heruntergeladen: crucial_ct48g56c46s5.pdf (2.3MB)
INFO:pdf_processor:pdfplumber: 15430 Zeichen extrahiert aus crucial_ct48g56c46s5.pdf
INFO:scraper:3/3 PDFs erfolgreich verarbeitet und hinzugefügt
```

## Fehlerbehandlung

### PDF zu groß
```
WARNING:pdf_processor:PDF zu groß: 15.2MB > 10MB
```
→ Erhöhe `MAX_PDF_SIZE_MB` in config.py

### Keine PDFs gefunden
```
INFO:scraper:PDF-Suche: 0 PDFs gefunden
```
→ System nutzt normale Web-Suche als Fallback

### PDF-Extraktion fehlgeschlagen
```
ERROR:pdf_processor:pdfplumber-Extraktion fehlgeschlagen
INFO:pdf_processor:Versuche PyPDF2...
```
→ System versucht alternative Methode

## Performance

- **PDF-Suche**: ~2-3 Sekunden
- **Download (5MB PDF)**: ~3-5 Sekunden
- **Text-Extraktion**: ~1-2 Sekunden pro PDF
- **Gesamt**: +5-10 Sekunden pro Anfrage (beim ersten Mal)
- **Cache-Hit**: +0 Sekunden (sofort)

## API-Quota

⚠️ **Wichtig**: PDF-Suche nutzt Google API-Quota:
- Standard: 100 Anfragen/Tag (kostenlos)
- Jede PDF-Suche = 2 API-Calls
- → Max. 50 Produkte/Tag mit PDF-Suche

## Deaktivierung

Falls Sie PDF-Suche temporär deaktivieren wollen:

```python
# In backend/config.py
ENABLE_PDF_SEARCH = False
```

Das System funktioniert dann wie vorher (nur Web-Scraping).

## Ordner-Struktur

```
backend/
├── data/
│   ├── pdfs/                    # Heruntergeladene PDFs (Cache)
│   │   ├── 3f8a2b1c_datasheet.pdf
│   │   ├── a9d4e7f2_manual.pdf
│   │   └── ...
│   ├── chroma_db/               # Vektordatenbank (inkl. PDF-Texte)
│   └── ...
├── pdf_processor.py             # PDF-Download & Extraktion
└── scraper.py                   # Erweitert um PDF-Suche
```

## Technische Details

### Unterstützte PDF-Formate
- ✅ Standard-PDFs (Text-basiert)
- ✅ PDFs mit eingebetteten Tabellen
- ✅ Mehrsprachige PDFs
- ⚠️ Gescannte PDFs (OCR-fähig mit pdfplumber)
- ❌ Verschlüsselte/Passwort-geschützte PDFs

### Extraktions-Strategie

1. **Primär: pdfplumber**
   - Bessere Text-Extraktion
   - Tabellen-Support
   - Layout-Erhaltung

2. **Fallback: PyPDF2**
   - Schneller
   - Geringerer Speicherbedarf
   - Weniger präzise

### Such-Queries

Das System optimiert Suchanfragen automatisch:

**Original**: `5600 48GB Crucial CL46 SO DIMM Artikel 141433 EAN 0649528929969`

**Optimiert für PDF-Suche**:
1. `5600 48GB Crucial CL46 SO DIMM filetype:pdf datasheet`
2. `5600 48GB Crucial CL46 SO DIMM filetype:pdf manual`
3. `5600 48GB Crucial CL46 SO DIMM filetype:pdf datenblatt`

→ Entfernt Artikel-Nr., EAN, MPN für bessere Ergebnisse

## Troubleshooting

### Problem: "PDF-Bibliotheken nicht installiert"
```bash
cd backend
source venv/bin/activate
pip install pypdf2==3.0.1 pdfplumber==0.10.3
```

### Problem: "Google Search nicht konfiguriert"
→ Siehe `GOOGLE_API_SETUP.md`

### Problem: PDFs werden nicht gefunden
1. Prüfe ob Produkt PDFs hat (nicht alle Hersteller bieten PDFs an)
2. Prüfe Google API Quota
3. Teste manuelle Suche: `"Produktname filetype:pdf"`

### Problem: PDF-Extraktion dauert zu lange
→ Reduziere `MAX_PDF_SIZE_MB` in config.py

## Zusammenfassung

Die PDF-Funktionalität erweitert das System erheblich:

- ✅ **Präzisere Daten**: Offizielle Herstellerinformationen
- ✅ **Automatisch**: Keine manuelle Konfiguration nötig
- ✅ **Intelligent**: Cache-System für Performance
- ✅ **Robust**: Fallback-Strategien bei Fehlern
- ✅ **Konfigurierbar**: An-/Ausschaltbar per Config

→ **Deutlich bessere Produkttexte mit offiziellen Hersteller-Daten!**
