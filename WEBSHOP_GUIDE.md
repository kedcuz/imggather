# 🎯 Webshop Produkttext-Generator mit KI-Training

## Neue Features

### 1. **Webshop-Textgenerierung** 📝

Generiert professionelle Produktbeschreibungen in verschiedenen Stilen:

- **Professional**: Sachlich und professionell
- **Casual**: Locker und freundlich (Du-Form)
- **Technical**: Detailliert mit allen Spezifikationen
- **Marketing**: Verkaufsorientiert und emotional

**Output:**
- Strukturierte Produktbeschreibung
- SEO Meta-Title (max. 60 Zeichen)
- SEO Meta-Description (max. 160 Zeichen)
- Keywords für SEO

### 2. **Feedback-System mit KI-Training** ⭐

Das System lernt kontinuierlich aus Ihrem Feedback:

#### Wie funktioniert das Training?

**Few-Shot Learning:**
- Gute Texte (4-5 Sterne) werden als Beispiele gespeichert
- Bei der nächsten Generierung nutzt das LLM diese Beispiele
- Das Modell lernt Ihren bevorzugten Stil

**Bewertungssystem:**
- ⭐ (1 Stern): Sehr schlecht - wird als Negativbeispiel gespeichert
- ⭐⭐ (2 Sterne): Schlecht
- ⭐⭐⭐ (3 Sterne): Okay
- ⭐⭐⭐⭐ (4 Sterne): Gut - wird für Few-Shot Learning genutzt
- ⭐⭐⭐⭐⭐ (5 Sterne): Exzellent - Top-Beispiel für zukünftige Generierungen

#### Verbesserungsprozess:

```
1. Text generieren
   ↓
2. Bewertung abgeben (1-5 Sterne)
   ↓
3. Optional: Verbesserte Version schreiben
   ↓
4. Feedback wird gespeichert
   ↓
5. Gute Beispiele (4-5 Sterne) werden beim nächsten Mal
   als Kontext dem LLM gegeben
   ↓
6. Modell generiert bessere Texte basierend auf Ihren Beispielen
```

### 3. **API-Endpunkte**

#### Text generieren:
```bash
POST /generate-webshop-text
{
  "product_name": "iPhone 15 Pro",
  "style": "professional"  # professional|casual|technical|marketing
}
```

#### Feedback geben:
```bash
POST /submit-feedback
{
  "product_name": "iPhone 15 Pro",
  "generated_text": "Der generierte Text...",
  "rating": 5,
  "user_comment": "Sehr gut! Vielleicht noch mehr Details zu...",
  "improved_version": "Meine verbesserte Version..."
}
```

#### Statistiken abrufen:
```bash
GET /feedback-stats
```

## 🔄 Training-Workflow

### Schnelles Training (Quick Feedback):
1. Produkttext generieren
2. Sofort Sterne vergeben (1-5)
3. System speichert Bewertung
4. Gute Texte werden automatisch für zukünftige Generierungen genutzt

### Detailliertes Training (Advanced Feedback):
1. Tab "Feedback geben" öffnen
2. Produktname, generierten Text einfügen
3. Bewertung abgeben
4. **Wichtig**: Eigene verbesserte Version schreiben
5. Absenden
6. System lernt aus Ihrer Verbesserung

### Best Practices für optimales Training:

**Für schnelles Lernen:**
- Geben Sie bei 4-5 Sterne Bewertungen eine verbesserte Version an
- Schreiben Sie konkrete Kommentare: "Mehr Details zu X", "Weniger technisch"
- Seien Sie konsistent in Ihrem Stil

**Datensammlung:**
- Nach 10-20 Bewertungen hat das System genug Daten
- Überprüfen Sie Statistiken im "Statistiken"-Tab
- "Trend" zeigt ob sich die Qualität verbessert

**Speicherorte:**
```
backend/data/feedback/
├── feedback_history.jsonl     # Alle Bewertungen
├── good_examples.jsonl        # 4-5 Sterne (für Few-Shot)
└── bad_examples.jsonl         # 1-2 Sterne (zum Vermeiden)
```

## 🚀 Verwendung

### Im Browser:
```
http://localhost:8000
```

### Tabs:
1. **📝 Text generieren**: Hauptfunktion - Produkttexte erstellen
2. **⭐ Feedback geben**: Detailliertes Feedback mit Verbesserungen
3. **📊 Statistiken**: Sehen Sie wie sich das System verbessert

## 💡 Wie das System besser wird

### Phase 1: Initiales Lernen (1-10 Texte)
- System generiert basierend auf RAG-Daten
- Noch keine Personalisierung

### Phase 2: Anpassung (10-50 Texte)
- System lernt Ihren bevorzugten Stil
- Few-Shot Learning beginnt zu wirken
- Durchschnittsbewertung steigt

### Phase 3: Optimiert (50+ Texte)
- Hochqualitative, konsistente Texte
- System kennt Ihre Präferenzen
- Minimale Nachbearbeitung nötig

## 🎓 Erweiterte Trainingsmöglichkeiten

### Fine-Tuning (Optional - Fortgeschritten):
Für echtes Fine-Tuning des Modells können Sie die gesammelten Daten nutzen:

1. Sammeln Sie 100+ bewertete Texte
2. Exportieren Sie gute Beispiele:
   ```bash
   cat backend/data/feedback/good_examples.jsonl > training_data.jsonl
   ```
3. Nutzen Sie Tools wie `llama.cpp` fine-tuning oder LoRA
4. Training dauert je nach Hardware mehrere Stunden

### RLHF-Simulation:
Das aktuelle System simuliert RLHF (Reinforcement Learning from Human Feedback):
- Positive Bewertungen = Reward
- Negative Bewertungen = Penalty
- System lernt was funktioniert

## 📊 Metriken beobachten

- **Total Feedback**: Anzahl Bewertungen
- **Durchschnittsbewertung**: Sollte über Zeit steigen
- **Trend**: "Stark verbessert" = System lernt erfolgreich
- **Bewertungsverteilung**: Idealerweise mehr 4-5 Sterne über Zeit

## ⚙️ Konfiguration

In `backend/config.py`:
```python
# Anzahl der Beispiele für Few-Shot Learning
TOP_K_FEEDBACK_EXAMPLES = 5

# LLM-Parameter für Kreativität
LLM_TEMPERATURE = 0.7  # Höher = kreativer, Niedriger = konservativer
```

## 🔒 Datenschutz

- Alle Daten bleiben lokal
- Keine Cloud-APIs
- Feedback wird nur lokal gespeichert
- Kann jederzeit gelöscht werden: `rm -rf backend/data/feedback/`

## 🆘 Troubleshooting

**Problem**: Texte verbessern sich nicht
- **Lösung**: Geben Sie mehr konkrete Verbesserungen an
- Schreiben Sie eigene Versionen bei Feedback
- Mindestens 10-20 Beispiele nötig

**Problem**: Zu generische Texte
- **Lösung**: Nutzen Sie "Technical" oder "Marketing" Stil
- Geben Sie Feedback was zu allgemein ist
- Schreiben Sie spezifischere Beispiele

**Problem**: Inkonsistenter Stil
- **Lösung**: Wählen Sie immer denselben Stil-Modus
- Bewerten Sie nur konsistente Texte positiv
