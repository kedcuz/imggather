# ✅ Verifizierte Keyword-Extraktion - Dokumentation

## 🎯 Problem: Aktuelle Keyword-Generierung

**VORHER (LLM-basiert):**
```python
# LLM generiert Keywords → kann erfinden!
KEYWORDS: Gaming, RGB, Ultra-Wide, 144Hz, Curved, HDR
# ❌ Problem: "144Hz" und "Curved" waren NICHT im Kontext!
```

**Risiken:**
- LLM erfindet typische Keywords für die Produktkategorie
- Keine Garantie dass Keyword im Kontext vorkommt
- Shop-Suchsystem findet Produkt bei falschen Queries
- SEO-Keywords nicht verifizierbar

---

## ✅ Lösung: Verifizierte Keyword-Extraktion

### Wie es funktioniert:

**1. Kategorie-basierte Extraktion mit Regex**
```python
categories = {
    'hersteller': r'\b(AMD|NVIDIA|Intel|Samsung|...)\b',
    'produkttyp': r'\b(Grafikkarte|Monitor|SSD|...)\b',
    'gpu_serie': r'\b(RTX|GTX|RX)\s+([\dTi]+)\b',
    'anschluss': r'\b(HDMI|DisplayPort|USB-C|...)\b',
    # ... 10 Kategorien insgesamt
}
```

**2. Nur Matches werden extrahiert**
```python
verified = keyword_extractor.extract_verified_keywords(
    product_name="Samsung S34C500GAU Monitor", 
    product_info=rag_context
)

# Output:
{
    'hersteller': ['Samsung'],
    'produkttyp': ['Monitor'],
    'auflösung': ['3440x1440'],
    'anschlüsse': ['2x HDMI', 'DisplayPort'],
    'farbe': ['Black'],
    'keywords_all': ['samsung', 'monitor', '3440x1440', ...],
    'search_terms': ['Samsung Monitor', 'Samsung 3440x1440', ...]
}
```

**3. SEO-Keywords nur aus verifizierten Daten**
```python
seo_keywords = keyword_extractor.generate_seo_keywords(verified)
# "Samsung, Monitor, 3440x1440, HDMI, DisplayPort, Black"
# ✅ ALLE Keywords waren im Kontext!
```

---

## 📊 Features

### 1. **10 Kategorien**
- **Hardware**: Hersteller, Produkttyp, GPU-Serie, CPU-Serie
- **Specs**: Speichertyp, Formfaktor, Anschlüsse
- **Physisch**: Farbe, Material
- **Eigenschaften**: Gaming, RGB, Wireless, etc.

### 2. **Numerische Extraktion**
```python
# Extrahiert automatisch:
'speicher': '16GB GDDR7'
'auflösung': '3440x1440'
'bildschirm': '34 Zoll'
'taktrate': '2850 MHz'
```

### 3. **Search Terms für Suchindex**
```python
search_terms = [
    'Samsung Monitor',           # Hersteller + Typ
    'Samsung 3440x1440',        # Hersteller + Spec
    'Samsung Monitor 3440x1440', # Kombination
    'UWQHD',                     # Wichtige Keywords
]
# Für Elasticsearch/Solr/Algolia optimiert
```

### 4. **Keyword-Validierung**
```python
# Falls du LLM-Keywords trotzdem nutzen willst:
llm_keywords = "Gaming, RGB, 144Hz, Curved"
validated = keyword_extractor.validate_keywords(llm_keywords, product_info)
# Output: "Gaming, RGB"  # 144Hz + Curved entfernt (nicht im Kontext)
```

---

## 🔍 Verwendung im System

### Backend Integration (bereits implementiert):

```python
# In webshop_generator.py
def generate_seo_text(self, product_name, product_info):
    # NEUE METHODE: Verifizierte Keywords VOR LLM
    verified_kw = keyword_extractor.extract_verified_keywords(
        product_name, 
        product_info
    )
    
    # Generiere SEO-Keywords (NUR verifizierte)
    seo_keywords = keyword_extractor.generate_seo_keywords(verified_kw)
    
    logger.info(f"✅ SEO-Keywords: {seo_keywords}")
    # ✅ SEO-Keywords (verifiziert): Samsung, Monitor, 3440x1440, HDMI, DisplayPort
    
    return {
        'keywords': seo_keywords,              # Für <meta name="keywords">
        'verified_keywords': verified_kw,      # Volle Struktur
        'search_terms': verified_kw['search_terms']  # Für Suchindex
    }
```

### Shop-Suchsystem Integration:

```python
# 1. Bei Produkt-Import
product = {
    'name': 'Samsung S34C500GAU Monitor',
    'description': generate_webshop_text(...),
    'seo': generate_seo_text(...)
}

# 2. Indexiere in Elasticsearch/Solr
search_index.add_document({
    'id': product_id,
    'name': product['name'],
    'keywords': product['seo']['keywords'],           # Komma-getrennt
    'search_terms': product['seo']['search_terms'],   # Array
    'hersteller': product['seo']['verified_keywords']['hersteller'],
    'produkttyp': product['seo']['verified_keywords']['produkttyp'],
    # ... weitere Kategorien
})

# 3. Suche mit Facetten
search_results = search_index.query(
    query="Monitor",
    filters={
        'hersteller': ['Samsung'],
        'auflösung': ['3440x1440']
    }
)
```

---

## 📈 Vorteile für Shop-Suche

### 1. **Facettierte Suche**
```json
{
  "hersteller": ["Samsung", "LG", "Dell"],
  "produkttyp": ["Monitor", "Laptop"],
  "auflösung": ["3440x1440", "2560x1440"],
  "anschlüsse": ["HDMI", "DisplayPort", "USB-C"]
}
```

### 2. **Verifizierte Filter**
- ✅ Nur Werte die tatsächlich vorkommen
- ❌ Keine "Gaming" Filter bei Office-Monitoren
- ❌ Keine "RGB" Filter wenn nicht im Produkt

### 3. **Bessere Relevanz**
```python
# Suche: "Samsung Gaming Monitor"
# Findet NUR Produkte mit:
- verified['hersteller'] = 'Samsung'
- verified['eigenschaft'] = 'Gaming'  
- verified['produkttyp'] = 'Monitor'

# NICHT: Alle Samsung-Produkte + alle Gaming-Produkte + alle Monitore
```

### 4. **Auto-Complete**
```python
# Nutze search_terms für Suggest-Feature
autocomplete_data = {
    'Samsung Monitor': 150,      # Anzahl Produkte
    'Samsung Gaming': 85,
    'Samsung 3440x1440': 23,
}
```

---

## 🧪 Test-Beispiele

### Beispiel 1: GPU
```python
Input:
  Name: "GigaByte GeForce RTX 5070 Ti Windforce OC V2"
  Context: "GPU: GeForce RTX 5070 Ti, Memory: 16GB GDDR7, Boost Clock: 2850 MHz"

Output:
{
  'hersteller': ['Gigabyte'],
  'produkttyp': ['Grafikkarte'],
  'gpu_serie': ['RTX 5070 Ti'],
  'speicher': ['16GB GDDR7'],
  'taktfrequenz': ['2850 MHz'],
  'keywords': 'Gigabyte, Grafikkarte, RTX 5070 Ti, 16GB GDDR7, Windforce'
}
```

### Beispiel 2: Monitor
```python
Input:
  Name: "Samsung S34C500GAU 34'' UWQHD Monitor"
  Context: "Display: 34 Zoll, Resolution: 3440x1440, Ports: 2x HDMI, 1x DisplayPort"

Output:
{
  'hersteller': ['Samsung'],
  'produkttyp': ['Monitor'],
  'bildschirm': ['34 Zoll'],
  'auflösung': ['3440x1440'],
  'anschlüsse': ['2x HDMI', 'DisplayPort'],
  'keywords': 'Samsung, Monitor, 34 Zoll, 3440x1440, HDMI, DisplayPort'
}
```

### Beispiel 3: Taschenmesser (wenig tech specs)
```python
Input:
  Name: "Victorinox Huntsman Taschenmesser schwarz"
  Context: "Hersteller: Victorinox, Farbe: schwarz, Material: Stahl, Funktionen: 15"

Output:
{
  'hersteller': ['Victorinox'],
  'produkttyp': ['Taschenmesser'],
  'farbe': ['schwarz'],
  'material': ['Stahl'],
  'keywords': 'Victorinox, Taschenmesser, schwarz'
}
# ✅ Keine erfundenen "Klingenlänge: 8cm" wenn nicht im Kontext!
```

---

## 🚀 Erweiterungen

### 1. **Custom Regex-Patterns**
```python
# Füge eigene Kategorien hinzu
keyword_extractor.categories['marke'] = r'\b(Nike|Adidas|Puma)\b'
keyword_extractor.categories['größe'] = r'\b(S|M|L|XL|XXL)\b'
```

### 2. **Synonym-Mapping**
```python
synonyms = {
    'GeForce': ['NVIDIA GeForce', 'GTX', 'RTX'],
    'Radeon': ['AMD Radeon', 'RX'],
    'Monitor': ['Display', 'Bildschirm', 'Screen']
}
```

### 3. **Hierarchische Kategorien**
```python
category_tree = {
    'Hardware': {
        'Grafikkarte': ['RTX 5070 Ti', 'RX 7900 XTX'],
        'Prozessor': ['Core i9', 'Ryzen 9']
    },
    'Peripherie': {
        'Monitor': ['UWQHD', 'QHD'],
        'Tastatur': ['Mechanisch', 'Gaming']
    }
}
```

---

## ✅ Status

**Implementiert:**
- ✅ VerifiedKeywordExtractor Klasse
- ✅ 10 Kategorien mit Regex-Patterns
- ✅ SEO-Keyword Generierung (verifiziert)
- ✅ Search Terms für Suchindex
- ✅ Keyword-Validierung (filtert LLM-Erfindungen)
- ✅ Integration in webshop_generator.py

**Bereit für:**
- Shop-Suchsystem (Elasticsearch/Solr/Algolia)
- Facettierte Suche
- Auto-Complete
- Filter-Navigation

**Test:** Starte Server und generiere Text - Logs zeigen verifizierte Keywords!
```
INFO:webshop_generator:✅ SEO-Keywords (verifiziert): Samsung, Monitor, 3440x1440, HDMI, DisplayPort
INFO:keyword_extractor:✅ 8 verifizierte Keywords extrahiert aus 5 Kategorien
```
