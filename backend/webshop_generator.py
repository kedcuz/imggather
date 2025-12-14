"""
Webshop-Textgenerator für Produktbeschreibungen
"""
import re
from typing import Dict, List, Optional
import logging
from config import (
    LLM_MODEL_PATH,
    LLM_CONTEXT_SIZE,
    LLM_MAX_TOKENS,
    LLM_TEMPERATURE,
)
from llama_cpp import Llama, LlamaGrammar
import os
import json
from keyword_extractor import keyword_extractor

# Google Generative AI imports (optional)
try:
    import google.generativeai as genai
    from google.generativeai.types import HarmCategory, HarmBlockThreshold
    GEMINI_SAFETY_AVAILABLE = True
except ImportError:
    GEMINI_SAFETY_AVAILABLE = False


def evaluate_text_quality(description: str, technical_specs: Dict, product_name: str) -> Dict[str, any]:
    """
    Automatische Qualitätsbewertung eines generierten Textes
    
    Returns:
        Dict mit:
        - overall_score: 1-100
        - has_prices: bool
        - has_urls: bool
        - has_numbering: bool
        - is_fliesstext: bool
        - correct_sentence_count: bool
        - is_german: bool
        - length_ok: bool
        - issues: List[str]
    """
    issues = []
    scores = {}
    
    # 1. Preis-Check
    price_patterns = [
        r'\d+[,.]?\d*\s*(?:€|EUR|Euro|euro)',
        r'\d+\s*%\s*(?:Rabatt|günstiger)',
        r'(?:günstig|billig|Preis|Sale|Deal|Angebot)'
    ]
    has_prices = any(re.search(pattern, description, re.IGNORECASE) for pattern in price_patterns)
    if has_prices:
        issues.append("Text enthält Preise oder Preishinweise")
        scores['price_check'] = 0
    else:
        scores['price_check'] = 100
    
    # 2. URL/Shop-Check
    url_patterns = [
        r'https?://[^\s]+',
        r'www\.[^\s]+',
        r'\b(?:Amazon|eBay|Geizhals|Idealo|MediaMarkt|Saturn)\b'
    ]
    has_urls = any(re.search(pattern, description, re.IGNORECASE) for pattern in url_patterns)
    if has_urls:
        issues.append("Text enthält URLs oder Shop-Namen")
        scores['url_check'] = 0
    else:
        scores['url_check'] = 100
    
    # 3. Nummerierung-Check (sollte Fließtext sein)
    numbering_patterns = [
        r'^\s*\d+[\.\)]',  # "1." oder "1)" am Zeilenanfang
        r'\n\s*\d+[\.\)]',  # Nummerierung nach Zeilenumbruch
        r'Erstens|Zweitens|Drittens',
        r'Punkt \d+',
    ]
    has_numbering = any(re.search(pattern, description, re.MULTILINE) for pattern in numbering_patterns)
    is_fliesstext = not has_numbering
    if has_numbering:
        issues.append("Text hat Nummerierungen statt Fließtext")
        scores['fliesstext_check'] = 0
    else:
        scores['fliesstext_check'] = 100
    
    # 4. Satzanzahl-Check (sollte 2 Absätze mit je 4 Sätzen haben)
    paragraphs = [p.strip() for p in description.split('\n\n') if p.strip()]
    sentences_per_paragraph = [len(re.findall(r'[.!?]+', p)) for p in paragraphs]
    
    correct_sentence_count = False
    if len(paragraphs) == 2:
        if all(count >= 3 and count <= 5 for count in sentences_per_paragraph):
            correct_sentence_count = True
            scores['structure_check'] = 100
        else:
            issues.append(f"Satzanzahl nicht korrekt: {sentences_per_paragraph} (soll 2 Absätze mit je 4 Sätzen)")
            scores['structure_check'] = 50
    else:
        issues.append(f"Falsche Absatzanzahl: {len(paragraphs)} (soll 2)")
        scores['structure_check'] = 30
    
    # 5. Sprach-Check (Deutsch)
    german_indicators = ['der', 'die', 'das', 'und', 'mit', 'für', 'durch', 'ist', 'wird', 'haben']
    english_indicators = ['the', 'and', 'with', 'for', 'is', 'are', 'have', 'this', 'that']
    
    text_lower = description.lower()
    german_count = sum(1 for word in german_indicators if f' {word} ' in text_lower)
    english_count = sum(1 for word in english_indicators if f' {word} ' in text_lower)
    
    is_german = german_count > english_count * 2
    if not is_german:
        issues.append("Text scheint nicht vollständig auf Deutsch zu sein")
        scores['language_check'] = 40
    else:
        scores['language_check'] = 100
    
    # 6. Längen-Check (sollte 200-600 Zeichen sein für 2 Absätze à 4 Sätze)
    length = len(description)
    length_ok = 200 <= length <= 800
    if not length_ok:
        if length < 200:
            issues.append(f"Text zu kurz: {length} Zeichen (min. 200)")
            scores['length_check'] = 50
        else:
            issues.append(f"Text zu lang: {length} Zeichen (max. 800)")
            scores['length_check'] = 70
    else:
        scores['length_check'] = 100
    
    # 7. Vergleichs-Check (sollte keine Vergleiche mit anderen Produkten haben)
    comparison_patterns = [
        r'\b(?:Vorgänger|Nachfolger|im Vergleich zu|verglichen mit|andere Modelle)\b'
    ]
    has_comparisons = any(re.search(pattern, description, re.IGNORECASE) for pattern in comparison_patterns)
    if has_comparisons:
        issues.append("Text enthält Vergleiche mit anderen Produkten")
        scores['comparison_check'] = 0
    else:
        scores['comparison_check'] = 100
    
    # Berechne Gesamt-Score (gewichteter Durchschnitt)
    weights = {
        'price_check': 20,
        'url_check': 15,
        'fliesstext_check': 15,
        'structure_check': 20,
        'language_check': 20,
        'length_check': 5,
        'comparison_check': 5
    }
    
    overall_score = sum(scores[key] * weights[key] / 100 for key in scores) / sum(weights.values()) * 100
    
    return {
        'overall_score': round(overall_score, 1),
        'has_prices': has_prices,
        'has_urls': has_urls,
        'has_numbering': has_numbering,
        'is_fliesstext': is_fliesstext,
        'correct_sentence_count': correct_sentence_count,
        'is_german': is_german,
        'length_ok': length_ok,
        'has_comparisons': has_comparisons,
        'issues': issues,
        'detailed_scores': scores
    }

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class WebshopTextGenerator:
    """Generiert Webshop-optimierte Produktbeschreibungen (lokal oder Gemini)"""
    
    def __init__(self, llm: Optional[Llama] = None, gemini_model=None, provider: str = "local"):
        self.llm = llm
        self.gemini_model = gemini_model
        self.provider = provider
        
        # Update keyword_extractor mit Gemini-Modell falls verfügbar
        if gemini_model:
            keyword_extractor.gemini_model = gemini_model
        
        logger.info(f"🎯 WebshopTextGenerator initialisiert: provider={provider}, gemini_model={'✅' if gemini_model else '❌'}, llm={'✅' if llm else '❌'}")
    
    def _generate_with_llm(self, prompt: str, max_tokens: int = 2048, temperature: float = 0.1) -> str:
        """
        Generiert Text mit dem konfigurierten LLM-Provider
        
        Args:
            prompt: Der Prompt
            max_tokens: Maximale Token-Anzahl
            temperature: Temperature (0.0-1.0)
            
        Returns:
            Generierter Text
        """
        if self.provider == "gemini" and self.gemini_model:
            # Google Gemini API mit deaktivierten Safety-Filtern
            try:
                # Korrekte Safety-Settings für Google Gemini
                if GEMINI_SAFETY_AVAILABLE:
                    safety_settings = {
                        HarmCategory.HARM_CATEGORY_HARASSMENT: HarmBlockThreshold.BLOCK_NONE,
                        HarmCategory.HARM_CATEGORY_HATE_SPEECH: HarmBlockThreshold.BLOCK_NONE,
                        HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: HarmBlockThreshold.BLOCK_NONE,
                        HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: HarmBlockThreshold.BLOCK_NONE,
                    }
                else:
                    safety_settings = None
                
                response = self.gemini_model.generate_content(
                    prompt,
                    generation_config={
                        'temperature': temperature,
                        'max_output_tokens': max_tokens,
                    },
                    safety_settings=safety_settings
                )
                
                # Prüfe ob Response blockiert wurde
                if not response.parts:
                    logger.warning(f"⚠️ Gemini blockiert (finish_reason: {response.candidates[0].finish_reason})")
                    logger.warning(f"Safety Ratings: {response.candidates[0].safety_ratings}")
                    # Fallback: Vereinfachten Prompt ohne technische Details versuchen
                    simple_prompt = prompt.split("Kontext:")[0] if "Kontext:" in prompt else prompt[:500]
                    response = self.gemini_model.generate_content(
                        simple_prompt,
                        generation_config={
                            'temperature': temperature,
                            'max_output_tokens': max_tokens,
                        },
                        safety_settings=safety_settings
                    )
                
                return response.text.strip()
            except Exception as e:
                logger.error(f"Gemini API Fehler: {e}")
                raise
        
        elif self.llm:
            # Lokales llama.cpp Modell
            response = self.llm(
                prompt,
                max_tokens=max_tokens,
                temperature=temperature,
                top_p=0.85,
                repeat_penalty=1.15,
                frequency_penalty=0.1,
                presence_penalty=0.0,
                stop=["\n\n\n", "```", "User:", "Assistant:", "Hinweis:", "Beispiel:"],
                echo=False
            )
            return response['choices'][0]['text'].strip()
        
        else:
            raise ValueError("Kein LLM-Provider verfügbar!")
    
    def _build_few_shot_examples(self, good_examples: List[Dict]) -> str:
        """Erstellt Few-Shot Examples aus gutem Feedback"""
        if not good_examples:
            return ""
        
        examples_text = "\n\nBeispiele für exzellente Produktbeschreibungen:\n\n"
        
        for i, example in enumerate(good_examples[:3], 1):
            text = example.get('improved_version') or example.get('generated_text', '')
            examples_text += f"Beispiel {i} - {example['product_name']}:\n{text}\n\n"
        
        return examples_text
    
    def _build_verified_context(self, product_info: str) -> Dict[str, str]:
        """Extrahiert NUR 100% verifizierbare Fakten aus Produktinformationen"""
        verified = {}
        
        # Ultra-strenge Patterns - nur absolut sichere Matches
        patterns = {
            # Hardware-Komponenten
            'GPU': r'(?:GPU|Grafikkarte|Graphics)(?:[:\s]+|\s+)([A-Z][A-Za-z0-9\s]+(?:Ti|XT|XTX|SUPER)?)(?:\s|,|\.|$)',
            'Prozessor': r'(?:CPU|Prozessor|Processor)[:\s]+([A-Za-z0-9\s\-]+(?:GHz)?)',
            'Speicher': r'(?:Memory|VRAM|RAM|Speicher)[:\s]+(\d+\s*(?:GB|MB)(?:\s+[A-Z0-9]+)?)',
            'Taktfrequenz': r'(?:Boost\s+)?(?:Clock|Takt|Frequency)[:\s]+(\d+\s*(?:MHz|GHz))',
            
            # Anschlüsse
            'Anschlüsse': r'(?:Ports?|Anschlüsse?|Outputs?|Connectors?)[:\s]+([0-9x\s]+(?:HDMI|DisplayPort|DP|USB-C|USB|Thunderbolt)[^.\n]{0,50})',
            
            # Display
            'Display': r'(?:Display|Screen|Bildschirm)[:\s]+(\d+[\.,]?\d*\s*(?:Zoll|inch|")(?:[^.\n]{0,80})?)',
            'Auflösung': r'(?:Resolution|Auflösung)[:\s]+(\d+\s*[xX×]\s*\d+(?:\s*(?:Pixel|px))?)',
            
            # Weitere Specs
            'Kühlung': r'(?:Cooling|Kühlung|Fans?)[:\s]+([0-9]+-?[Ff]an[^.\n]{0,30})',
            'Gewicht': r'(?:Weight|Gewicht)[:\s]+(\d+[\.,]?\d*\s*(?:g|kg|Gramm|Kilogramm))',
            'Abmessungen': r'(?:Dimensions?|Abmessungen?|Maße)[:\s]+(\d+[^.\n]{0,40}(?:mm|cm))',
        }
        
        for spec_name, pattern in patterns.items():
            match = re.search(pattern, product_info, re.IGNORECASE)
            if match:
                value = match.group(1).strip()
                # Strenge Validierung
                if 2 <= len(value) <= 100 and not value.isspace():
                    # Bereinige überschüssige Leerzeichen
                    value = re.sub(r'\s+', ' ', value)
                    verified[spec_name] = value
        
        # LLM-basierte Extraktion für zusätzliche Specs (immer ausführen wenn Gemini verfügbar)
        if self.gemini_model:
            logger.info(f"🤖 Starte LLM-Spec-Extraktion (Regex fand {len(verified)} Specs)")
            llm_specs = self._extract_specs_with_llm(product_info)
            # Merge: LLM ergänzt Regex (keine Duplikate)
            for key, value in llm_specs.items():
                if key not in verified and value:
                    verified[key] = value
                    logger.info(f"🤖 LLM-Spec hinzugefügt: {key} = {value}")
        else:
            logger.debug("Kein Gemini-Modell für LLM-Spec-Extraktion verfügbar")
        
        return verified
    
    def _extract_specs_with_llm(self, product_info: str) -> Dict[str, str]:
        """
        Nutzt LLM um zusätzliche Tech-Specs zu extrahieren (ergänzt Regex)
        
        Args:
            product_info: Produktinformationen
            
        Returns:
            Dict mit zusätzlichen Specs
        """
        if not self.gemini_model:
            return {}
        
        prompt = f"""Extrahiere technische Spezifikationen aus diesem Text.

{product_info[:1000]}

WICHTIG:
- NUR Fakten die WIRKLICH im Text stehen
- KEINE Erfindungen oder Annahmen
- Format: Kategorie: Wert

Beispiel:
Bildwiederholrate: 165Hz
Panel-Typ: IPS
Reaktionszeit: 1ms

DEINE SPECS (max. 5):"""

        try:
            response = self.gemini_model.generate_content(
                prompt,
                generation_config={'temperature': 0.0, 'max_output_tokens': 300}
            )
            
            if not response.parts:
                logger.warning("Gemini blockiert bei Tech-Spec-Extraktion")
                return {}
            
            specs_text = response.text.strip()
            specs = {}
            
            # Parse "Kategorie: Wert" Format
            for line in specs_text.split('\n'):
                if ':' in line:
                    parts = line.split(':', 1)
                    if len(parts) == 2:
                        key = parts[0].strip()
                        value = parts[1].strip()
                        
                        # Validiere: Muss im Original-Text vorkommen
                        if value.lower() in product_info.lower() and len(value) >= 2:
                            specs[key] = value
            
            if specs:
                logger.info(f"🤖 LLM-Specs: {len(specs)} zusätzliche gefunden: {', '.join(specs.keys())}")
            
            return specs
            
        except Exception as e:
            logger.error(f"Fehler bei LLM-Spec-Extraktion: {e}")
            return {}
    
    def _extract_specs_from_context(self, context: str) -> Dict[str, Dict[str, str]]:
        """Fallback: Extrahiert Specs aus Context wenn LLM keine liefert"""
        verified = self._build_verified_context(context)
        # Konvertiere zu altem Format für Kompatibilität
        return {k: {"Wert": v} for k, v in verified.items()}
    
    def _create_output_grammar(self) -> LlamaGrammar:
        """Erstellt GBNF Grammar für strukturierte Ausgabe"""
        # Vereinfachte Grammar - GBNF ist sehr strikt mit Syntax
        grammar_str = r'''root ::= text

text ::= [^\x00]+
'''
        return LlamaGrammar.from_string(grammar_str)
    
    def generate_product_description(self, 
                                    product_name: str,
                                    product_info: str,
                                    style: str = "professional",
                                    good_examples: Optional[List[Dict]] = None) -> Dict[str, any]:
        """
        Generiert Webshop-Produktbeschreibung
        
        Args:
            product_name: Name des Produkts
            product_info: Gesammelte Informationen über das Produkt
            style: professional | casual | technical | marketing
            good_examples: Gute Beispiele aus Feedback (Few-Shot Learning)
            
        Returns:
            Dict mit 'description' (Fließtext) und 'technical_specs' (strukturierte Daten)
        """
        
        # Style-spezifische Anweisungen
        style_instructions = {
            'professional': 'Schreibe eine professionelle, sachliche Produktbeschreibung.',
            'casual': 'Schreibe eine lockere, freundliche Produktbeschreibung mit Du-Form.',
            'technical': 'Schreibe eine detaillierte, technische Produktbeschreibung mit allen Spezifikationen.',
            'marketing': 'Schreibe eine überzeugende, verkaufsorientierte Produktbeschreibung die Emotionen weckt.'
        }
        
        instruction = style_instructions.get(style, style_instructions['professional'])
        
        # Few-Shot Examples einbinden wenn vorhanden
        few_shot_text = self._build_few_shot_examples(good_examples) if good_examples else ""
        
        # Extrahiere verifizierte Specs VOR der Generierung
        verified_specs = self._build_verified_context(product_info)
        
        if verified_specs:
            logger.info(f"✅ {len(verified_specs)} verifizierte Specs gefunden: {', '.join(verified_specs.keys())}")
        else:
            logger.warning("⚠️ Keine verifizierbaren Specs im Kontext gefunden")
        
        # Erstelle JSON-String der verifizierten Specs für den Prompt
        verified_json = json.dumps(verified_specs, ensure_ascii=False, indent=2) if verified_specs else "(keine verifizierbaren Specs gefunden)"
        
        # Kompakter Prompt mit verifizierten Specs
        prompt = f"""Deutscher E-Commerce Text. {instruction}

Produkt: {product_name}

✅ VERIFIZIERTE TECHNISCHE DATEN (NUR DIESE VERWENDEN):
{verified_json}

Zusatz-Info (nur zur Inspiration, NICHT zitieren):
{product_info[:800]}
{few_shot_text}

REGELN:
- NUR Deutsch, korrekte Grammatik
- KEINE Preise, Rabatte, Verfügbarkeit, Vergleiche

AUFGABE:
1. Schreibe 2 Absätze à 4 Sätze (FAB-Methode)
2. DANN: Schreibe die VERIFIZIERTEN Specs von oben ab (Format: "Kategorie: Wert")
   - NUR die Specs die in ✅ VERIFIZIERTE DATEN stehen!
   - KEINE zusätzlichen erfundenen Specs!

DEIN TEXT:
"""

        if not self.llm and not self.gemini_model:
            return self._fallback_description_structured(product_name, product_info)
        
        try:
            # Generiere mit konfiguriertem Provider
            text = self._generate_with_llm(prompt, max_tokens=2048, temperature=0.2)
            
            logger.info(f"🔍 LLM-Output (erste 800 Zeichen): {text[:800]}")
            logger.info(f"📊 LLM-Output Zeilen-Anzahl: {len(text.split(chr(10)))}")
            
            # Parse strukturiertes Text-Format statt JSON
            lines = text.split('\n')
            description_lines = []
            tech_specs = {}
            current_section = 'description'
            
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                    
                # Erkenne technische Daten (Format: "Kategorie: Wert")
                # WICHTIG: Nur kurze Zeilen mit Doppelpunkt am Anfang sind Specs
                # Lange Sätze mit Doppelpunkt sind Teil der Beschreibung
                if ':' in line and len(line) < 100 and not line.startswith(('Der', 'Das', 'Die', 'Ein', 'Mit', 'Für', 'In', 'Auf', 'Bei', 'Es', 'Sie', 'Wir', 'Diese', 'Dieses')):
                    # Prüfe ob es wirklich ein Spec ist (z.B. "Display: 34 Zoll")
                    parts = line.split(':', 1)
                    if len(parts) == 2:
                        category = parts[0].strip()
                        values = parts[1].strip()
                        # Nur als Spec werten wenn Kategorie kurz (< 30 Zeichen) und keine Satzzeichen
                        if len(category) < 30 and not any(c in category for c in ['.', ',', '!', '?', ';']):
                            current_section = 'specs'
                            # Konvertiere in nested dict Format
                            tech_specs[category] = {"Wert": values}
                            continue
                
                # Alles andere ist Beschreibung
                if current_section == 'description' or (current_section == 'specs' and '.' in line):
                    description_lines.append(line)
            
            # Kombiniere Beschreibungstext
            if description_lines:
                # Teile in 2 Absätze à 4 Sätze
                para1 = ' '.join(description_lines[:4]) if len(description_lines) >= 4 else ' '.join(description_lines)
                para2 = ' '.join(description_lines[4:8]) if len(description_lines) > 4 else ''
                description = f"{para1}\n\n{para2}".strip()
                logger.info(f"✅ Description parsed: {len(description_lines)} Zeilen → {len(description)} Zeichen")
            else:
                description = ""
                logger.warning(f"⚠️ Keine Description-Zeilen gefunden! description_lines ist leer")
            
            # Wenn keine Tech Specs gefunden: Versuche aus Context zu extrahieren
            if not tech_specs and product_info:
                logger.info("Keine Tech-Specs im generierten Text, nutze Fallback mit Context")
                tech_specs = self._extract_specs_from_context(product_info)
            
            if description:
                result = {
                    'description': self._remove_price_mentions(description),
                    'technical_specs': tech_specs if tech_specs else {"Hinweis": {"Wert": "Keine technischen Daten verfügbar"}}
                }
                result = self._clean_result(result)
                logger.info(f"Produktbeschreibung für '{product_name}' generiert (Text-Format, {len(tech_specs)} Specs)")
                return result
            else:
                logger.warning(f"Konnte Text nicht parsen (0 Description Lines, 0 Spec Lines), nutze Fallback")
                return self._fallback_description_structured(product_name, product_info)
            
        except Exception as e:
            logger.error(f"Fehler bei Textgenerierung: {e}")
            return self._fallback_description_structured(product_name, product_info)
    
    def generate_seo_text(self, product_name: str, product_info: str) -> Dict[str, str]:
        """
        Generiert SEO-optimierte Texte mit VERIFIZIERTEN Keywords
        
        Returns:
            Dict mit 'meta_title', 'meta_description', 'keywords', 'verified_keywords'
        """
        # NEUE METHODE: Extrahiere verifizierte Keywords VOR LLM-Generierung
        verified_kw = keyword_extractor.extract_verified_keywords(
            product_name, 
            product_info,
            include_numeric=True
        )
        
        # Generiere SEO-Keywords aus verifizierten Daten (Regex-basiert)
        seo_keywords = keyword_extractor.generate_seo_keywords(verified_kw)
        
        # OPTIONAL: Ergänze mit LLM-Keywords
        llm_keywords = keyword_extractor.extract_keywords_with_llm(product_name, product_info)
        if llm_keywords:
            # Kombiniere: Regex + LLM (ohne Duplikate)
            existing = set(seo_keywords.lower().split(', '))
            additional = [kw for kw in llm_keywords if kw.lower() not in existing]
            if additional:
                seo_keywords = seo_keywords + ', ' + ', '.join(additional[:5])  # Max 5 zusätzliche
                logger.info(f"🤖 LLM erweitert Keywords: +{len(additional)} ({', '.join(additional[:3])}...)")
        
        logger.info(f"✅ SEO-Keywords (Regex + LLM): {seo_keywords}")
        logger.info(f"📊 Keyword-Kategorien: {', '.join(k for k in verified_kw.keys() if k not in ['keywords_all', 'search_terms'])}")
        
        # Generiere Meta-Title und Description mit LLM (ohne Keywords - die sind schon verifiziert)
        prompt = f"""[INST] Erstelle SEO-optimierte Meta-Tags für:

Produkt: {product_name}
Informationen: {product_info[:1000]}

WICHTIGE REGELN:
- NIEMALS Preise, Euro-Beträge oder Rabatte
- NIEMALS URLs, Website-Namen oder Shop-Namen
- NIEMALS "günstig", "billig", "Angebot"

Generiere NUR:
1. Meta Title (max. 60 Zeichen, produktfokussiert)
2. Meta Description (max. 160 Zeichen, überzeugend)

Format:
META_TITLE: [titel]
META_DESC: [beschreibung]

Antworte NUR im Format oben. [/INST]

"""

        if not self.llm and not self.gemini_model:
            return {
                'meta_title': f"{product_name} - Hochwertige Qualität",
                'meta_description': f"{product_name} - Professionelles Produkt mit erstklassigen Eigenschaften.",
                'keywords': seo_keywords,
                'verified_keywords': verified_kw
            }
        
        try:
            # Generiere mit konfiguriertem Provider (lokal oder Gemini)
            text = self._generate_with_llm(prompt, max_tokens=200, temperature=0.3)
            
            # Parse die Antwort
            seo_data = {
                'keywords': seo_keywords,  # Verifizierte Keywords
                'verified_keywords': verified_kw,  # Volle Struktur
                'search_terms': verified_kw.get('search_terms', [])  # Für Suchindex
            }
            
            for line in text.split('\n'):
                if 'META_TITLE:' in line:
                    title = line.split('META_TITLE:')[1].strip()
                    seo_data['meta_title'] = self._remove_price_mentions(title)[:60]
                elif 'META_DESC:' in line:
                    desc = line.split('META_DESC:')[1].strip()
                    seo_data['meta_description'] = self._remove_price_mentions(desc)[:160]
            
            # Bereinige URLs und Shop-Namen
            seo_data = self._remove_urls_and_shops(seo_data)
            
            return seo_data
            
        except Exception as e:
            logger.error(f"Fehler bei SEO-Generierung: {e}")
            return {
                'meta_title': f"{product_name} - Hochwertige Qualität",
                'meta_description': f"{product_name} - Professionelles Produkt.",
                'keywords': seo_keywords,
                'verified_keywords': verified_kw
            }
    
    def _remove_urls_and_shops(self, seo_data: Dict[str, str]) -> Dict[str, str]:
        """
        Entfernt URLs und Shop-Namen aus SEO-Daten
        """
        import re
        
        # Liste bekannter Shop-Namen und Plattformen
        shop_patterns = [
            r'\b(?:Amazon|eBay|Geizhals|Idealo|MediaMarkt|Saturn|Conrad|Cyberport|Alternate|Mindfactory|Notebooksbilliger)\b',
            r'\b(?:Otto|Zalando|About You|Kaufland|Real|Rewe|dm|Rossmann|Douglas)\b',
            r'\b(?:Apple\.com|Samsung\.com|Dell\.com|HP\.com|Lenovo\.com)\b',
        ]
        
        # URL-Muster
        url_pattern = r'https?://[^\s]+|www\.[^\s]+|\.[a-z]{2,}(?:/[^\s]*)?'
        
        for key in seo_data:
            if isinstance(seo_data[key], str):
                # Entferne URLs
                seo_data[key] = re.sub(url_pattern, '', seo_data[key], flags=re.IGNORECASE)
                
                # Entferne Shop-Namen
                for pattern in shop_patterns:
                    seo_data[key] = re.sub(pattern, '', seo_data[key], flags=re.IGNORECASE)
                
                # Entferne "bei [Shop]", "auf [Website]", etc.
                seo_data[key] = re.sub(r'\b(?:bei|auf|von|durch)\s+[A-Z][a-z]+(?:\.[a-z]{2,})?\b', '', seo_data[key])
                
                # Bereinige mehrfache Leerzeichen und Satzzeichen
                seo_data[key] = re.sub(r'\s+', ' ', seo_data[key]).strip()
                seo_data[key] = re.sub(r'\s*,\s*,\s*', ', ', seo_data[key])  # Doppelte Kommata
                seo_data[key] = re.sub(r'\s*-\s*-\s*', ' - ', seo_data[key])  # Doppelte Bindestriche
        
        return seo_data
    
    def _remove_price_mentions(self, text: str) -> str:
        """
        Entfernt Preisangaben aus dem Text
        Regex-basierte Post-Processing Funktion
        """
        import re
        
        # Entferne Euro-Beträge (z.B. "99,99 €", "EUR 50", "50 Euro")
        text = re.sub(r'\d+[,.]?\d*\s*(?:€|EUR|Euro|euro)', '', text, flags=re.IGNORECASE)
        
        # Entferne Preis-Ranges (z.B. "zwischen 50 und 100 Euro")
        text = re.sub(r'zwischen\s+\d+[,.]?\d*\s+und\s+\d+[,.]?\d*\s*(?:€|EUR|Euro)', '', text, flags=re.IGNORECASE)
        
        # Entferne "ab XX Euro", "nur XX €", etc.
        text = re.sub(r'(?:ab|nur|für|kostet|Preis:?)\s+\d+[,.]?\d*\s*(?:€|EUR|Euro)', '', text, flags=re.IGNORECASE)
        
        # Entferne Prozentangaben für Rabatte (z.B. "20% Rabatt", "50 % günstiger")
        text = re.sub(r'\d+\s*%\s*(?:Rabatt|günstiger|billiger|Ersparnis)', '', text, flags=re.IGNORECASE)
        
        # Entferne "UVP", "Listenpreis", "Marktpreis" mit Beträgen
        text = re.sub(r'(?:UVP|Listenpreis|Marktpreis|Streichpreis):?\s*\d+[,.]?\d*\s*(?:€|EUR|Euro)?', '', text, flags=re.IGNORECASE)
        
        # Entferne allgemeine Preis-Wörter
        text = re.sub(r'\b(?:günstig|billig|Schnäppchen|Angebot|Sale|Deal|Sonderpreis|Aktionspreis)\b', '', text, flags=re.IGNORECASE)
        
        # Entferne "beste Preise", "Top-Preis", "Bestpreis", etc.
        text = re.sub(r'\b(?:beste|top|bester|günstigster|niedrigster)?\s*Prei[s]?[e]?\b', '', text, flags=re.IGNORECASE)
        
        # Entferne "versandkostenfrei", "gratis Versand", etc.
        text = re.sub(r'\b(?:versandkostenfrei|gratis\s*Versand|kostenlos[er]?\s*Versand|frei[er]?\s*Versand)\b', '', text, flags=re.IGNORECASE)
        
        # Entferne Verweise auf andere Versionen/Modelle
        text = re.sub(r'\b(?:Vorgänger|Nachfolger|Vorgängermodell|Nachfolgemodell|frühere[rs]?\s+Version|neue[rs]?\s+Version)\b', '', text, flags=re.IGNORECASE)
        text = re.sub(r'\b(?:im\s+Vergleich\s+zu|verglichen\s+mit|anders\s+als|ähnlich\s+wie)\s+[A-Z][^\s.]+', '', text, flags=re.IGNORECASE)
        text = re.sub(r'\b(?:andere\s+Modelle|alternative\s+Produkte|Konkurrenz|Mitbewerber)\b', '', text, flags=re.IGNORECASE)
        
        # Bereinige doppelte Leerzeichen und Satzzeichen
        text = re.sub(r'\s+', ' ', text)
        text = re.sub(r'\s*-\s*$', '', text)  # Bindestriche am Ende
        text = re.sub(r'^\s*-\s*', '', text)  # Bindestriche am Anfang
        
        return text.strip()
    
    def _extract_data_from_broken_json(self, text: str, product_name: str, product_info: str) -> Dict[str, any]:
        """
        Versucht Daten aus fehlerhaftem JSON zu extrahieren
        """
        import re
        
        result = {
            "description": "",
            "technical_specs": {}
        }
        
        # Versuche Description zu extrahieren
        desc_match = re.search(r'"description"\s*:\s*"([^"]+)"', text, re.DOTALL)
        if desc_match:
            result['description'] = desc_match.group(1)
        else:
            # Nutze ersten Textblock als Description
            result['description'] = f"{product_name}\n\n{product_info[:500]}"
        
        # Versuche technical_specs zu extrahieren
        specs_match = re.search(r'"technical_specs"\s*:\s*\{(.+)\}', text, re.DOTALL)
        if specs_match:
            # Einfache Key-Value Extraktion
            specs_text = specs_match.group(1)
            categories = re.findall(r'"([^"]+)"\s*:\s*\{([^}]+)\}', specs_text)
            for category, content in categories:
                result['technical_specs'][category] = {}
                pairs = re.findall(r'"([^"]+)"\s*:\s*"([^"]+)"', content)
                for key, value in pairs:
                    result['technical_specs'][category][key] = value
        
        logger.info(f"Daten aus gebrochenem JSON extrahiert für '{product_name}'")
        return self._clean_result(result)
    
    def _clean_result(self, result: Dict[str, any]) -> Dict[str, any]:
        """
        Bereinigt das Ergebnis von Preisangaben
        """
        # Bereinige Description
        if 'description' in result:
            result['description'] = self._remove_price_mentions(result['description'])
        
        # Bereinige Technical Specs (falls Preise dort auftauchen)
        if 'technical_specs' in result and isinstance(result['technical_specs'], dict):
            cleaned_specs = {}
            for category, specs in result['technical_specs'].items():
                if isinstance(specs, dict):
                    cleaned_category_specs = {}
                    for key, value in specs.items():
                        # Entferne Preis-bezogene Keys
                        if not any(word in key.lower() for word in ['preis', 'price', 'cost', 'euro', '€']):
                            if isinstance(value, str):
                                cleaned_category_specs[key] = self._remove_price_mentions(value)
                            else:
                                cleaned_category_specs[key] = value
                    if cleaned_category_specs:  # Nur wenn Kategorie nicht leer
                        cleaned_specs[category] = cleaned_category_specs
                else:
                    cleaned_specs[category] = specs
            result['technical_specs'] = cleaned_specs
        
        return result
    
    def _fallback_description_structured(self, product_name: str, product_info: str) -> Dict[str, any]:
        """Fallback wenn LLM nicht verfügbar - gibt strukturierte Daten zurück"""
        return {
            "description": f"{product_name}\n\n{product_info[:500]}...\n\nHinweis: LLM-Modell nicht geladen. Zeige Rohinformationen.",
            "technical_specs": {
                "Allgemein": {
                    "Produktname": product_name,
                    "Status": "Rohdaten (LLM nicht verfügbar)"
                }
            }
        }
    
    def _fallback_description(self, product_name: str, product_info: str) -> str:
        """Legacy Fallback - behalten für Kompatibilität"""
        return f"""**{product_name}**

**Kurzbeschreibung:**
{product_info[:300]}...

**Produktinformationen:**
{product_info[:1500]}

Hinweis: LLM-Modell nicht geladen. Zeige Rohinformationen.
Bitte laden Sie ein LLM-Modell für optimierte Produktbeschreibungen.
"""
