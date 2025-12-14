# Google Custom Search API - Setup Anleitung

## 1. Google API Key erstellen

1. Gehe zu [Google Cloud Console](https://console.cloud.google.com/)
2. Erstelle ein neues Projekt oder wähle ein bestehendes
3. Navigiere zu "APIs & Services" → "Library"
4. Suche nach "Custom Search API" und aktiviere sie
5. Gehe zu "APIs & Services" → "Credentials"
6. Klicke auf "Create Credentials" → "API Key"
7. Kopiere den API Key

## 2. Custom Search Engine ID erstellen

1. Gehe zu [Programmable Search Engine](https://programmablesearchengine.google.com/)
2. Klicke auf "Add" oder "Get Started"
3. Wähle "Search the entire web"
4. Gib einen Namen ein (z.B. "Product Information Search")
5. Klicke auf "Create"
6. Kopiere die "Search engine ID" (CSE ID)

## 3. Konfiguration

1. Kopiere `.env.example` zu `.env`:
   ```bash
   cp .env.example .env
   ```

2. Öffne `.env` und füge deine Keys ein:
   ```
   GOOGLE_API_KEY=dein_api_key_hier
   GOOGLE_CSE_ID=deine_cse_id_hier
   ```

3. Starte den Server neu:
   ```bash
   ./start.sh
   ```

## Vorteile der Google Search API

✅ **Aktuelle Daten** - Echte Echtzeit-Suchergebnisse
✅ **Hohe Qualität** - Google's Ranking-Algorithmus
✅ **Breite Abdeckung** - Zugriff auf Millionen Quellen
✅ **Kostenlos** - 100 Anfragen pro Tag gratis

## Kosten

- **Kostenlos**: 100 Suchanfragen pro Tag
- **Bezahlt**: $5 pro 1.000 zusätzliche Anfragen (max. 10.000/Tag)

## Fallback-Modus

Wenn keine API-Keys konfiguriert sind, nutzt das System automatisch vordefinierte Quellen:
- Wikipedia (DE/EN)
- Amazon
- Geizhals
- Notebookcheck

Der Server läuft auch ohne Google API!
