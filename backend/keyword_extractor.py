"""
Verifizierte Keyword-Extraktion für Shop-Suchsystem
Extrahiert NUR tatsächlich vorhandene Keywords aus Produktkontext
"""
import re
import json
from typing import Dict, List, Set, Optional
import logging

# Gemini API Import (optional)
try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False

logger = logging.getLogger(__name__)


class VerifiedKeywordExtractor:
    """Extrahiert und verifiziert Keywords aus Produktinformationen"""
    
    def __init__(self, gemini_model=None):
        """
        Args:
            gemini_model: Optional Google Gemini Modell für KI-basierte Extraktion
        """
        self.gemini_model = gemini_model
        
        # Kategorien für strukturierte Keywords
        self.categories = {
            # Hardware-Kategorien
            'hersteller': r'\b(AMD|NVIDIA|Intel|Apple|Samsung|LG|Sony|Asus|MSI|Gigabyte|EVGA|Corsair|Crucial|Western\s+Digital|Seagate|Kingston|G\.?Skill|Thermaltake|Noctua|be\s+quiet!?|Fractal\s+Design|Lian\s+Li|NZXT|Razer|Logitech|SteelSeries|HyperX|Lenovo|HP|Dell|Acer|ViewSonic|BenQ|Philips|Victorinox|Abus|Ooono|Aura)\b',
            
            'produkttyp': r'\b(Grafikkarte|GPU|Prozessor|CPU|Mainboard|Motherboard|RAM|Speicher|SSD|HDD|Festplatte|Netzteil|PSU|Gehäuse|Case|Kühler|Lüfter|Monitor|Display|Bildschirm|Tastatur|Keyboard|Maus|Mouse|Headset|Kopfhörer|Smartphone|Handy|Tablet|Laptop|Notebook|Desktop|PC|Server|Router|Switch|NAS|Taschenmesser|Messer|Schloss|Fahrradschloss|Parkscheibe|Bilderrahmen|Photoframe)\b',
            
            'gpu_serie': r'\b(GeForce|Radeon|RTX|GTX|RX|Arc|Iris|UHD|Vega)\s+([\dTiXTXSUPER\s]+)\b',
            
            'cpu_serie': r'\b(Core\s+i[3579]|Ryzen\s+[3579]|Threadripper|Xeon|Celeron|Pentium|Athlon|EPYC)\s*([\d\w\-]*)',
            
            'speichertyp': r'\b(DDR[2345]|GDDR[567]|HBM[23]?|LPDDR[345])\b',
            
            'formfaktor': r'\b(ATX|Micro-ATX|Mini-ITX|E-ATX|EATX|SSI-EEB|2\.5"|3\.5"|M\.2|NVMe|PCIe|mATX|µATX)\b',
            
            'anschluss': r'\b(HDMI|DisplayPort|DP|USB-C|USB\s*3\.[012]|USB\s*2\.0|Thunderbolt\s*[34]|VGA|DVI|PCIe\s*[345]\.0|SATA\s*III?)\b',
            
            'farbe': r'\b(schwarz|weiß|grau|silber|rot|blau|grün|gelb|orange|pink|rosa|lila|braun|beige|transparent|RGB|black|white|silver|blue|red|green)\b',
            
            'material': r'\b(Aluminium|Metall|Kunststoff|Glas|Leder|Stahl|Carbon|Titan|Keramik|Holz)\b',
            
            'eigenschaft': r'\b(Gaming|Professional|Business|Home|Office|Creator|Workstation|Budget|Premium|Enthusiast|OC|Overclocked|Silent|Passiv|Aktiv|RGB|ARGB|Modular|Non-Modular|Semi-Modular|Wassergekühlt|Luftgekühlt|Wireless|Kabellos|Mechanisch|Optisch)\b',
        }
        
        # Stop-Words (zu generisch für Shop-Suche)
        self.stopwords = {
            'der', 'die', 'das', 'ein', 'eine', 'mit', 'und', 'oder', 'für',
            'bei', 'von', 'zu', 'im', 'am', 'an', 'auf', 'aus', 'zum', 'zur',
            'ist', 'hat', 'wird', 'kann', 'muss', 'soll', 'neue', 'neuer', 'neues',
            'cm', 'mm', 'kg', 'gb', 'mb', 'tb', 'ghz', 'mhz', 'watt', 'volt'
        }
        
    def extract_verified_keywords(self, 
                                  product_name: str, 
                                  product_info: str,
                                  include_numeric: bool = True) -> Dict[str, List[str]]:
        """
        Extrahiert verifizierte Keywords aus Produktkontext
        
        Args:
            product_name: Produktname
            product_info: Produktinformationen (RAG-Kontext)
            include_numeric: Ob numerische Werte inkludiert werden sollen
            
        Returns:
            Dict mit kategorisierten Keywords:
            {
                'hersteller': ['Gigabyte'],
                'produkttyp': ['Grafikkarte'],
                'gpu_serie': ['RTX 5070 Ti'],
                'speicher': ['16GB GDDR7'],
                'keywords_all': [...],  # Alle kombinierten Keywords
                'search_terms': [...]   # Optimiert für Suchindex
            }
        """
        combined_text = f"{product_name} {product_info}"
        
        verified = {}
        all_keywords = set()
        
        # 1. Kategorie-basierte Extraktion
        for category, pattern in self.categories.items():
            matches = re.finditer(pattern, combined_text, re.IGNORECASE)
            unique_matches = set()
            
            for match in matches:
                if match.groups():
                    # Nutze Gruppen falls vorhanden (z.B. GPU-Serie)
                    keyword = ' '.join(g for g in match.groups() if g).strip()
                else:
                    keyword = match.group(0).strip()
                
                # Normalisiere
                keyword = re.sub(r'\s+', ' ', keyword)
                
                if len(keyword) >= 2 and keyword.lower() not in self.stopwords:
                    unique_matches.add(keyword)
                    all_keywords.add(keyword.lower())
            
            if unique_matches:
                verified[category] = sorted(unique_matches)
        
        # 2. Numerische Werte extrahieren (Speichergröße, Auflösung, etc.)
        if include_numeric:
            numeric_specs = self._extract_numeric_specs(combined_text)
            if numeric_specs:
                verified['spezifikationen'] = numeric_specs
                all_keywords.update(s.lower() for s in numeric_specs)
        
        # 3. Wichtige Einzelwörter aus Produktname
        name_keywords = self._extract_significant_words(product_name)
        if name_keywords:
            verified['produktname_keywords'] = name_keywords
            all_keywords.update(k.lower() for k in name_keywords)
        
        # 4. Generiere Suchterme (für Elasticsearch/Solr)
        search_terms = self._generate_search_terms(verified)
        
        verified['keywords_all'] = sorted(all_keywords)
        verified['search_terms'] = search_terms
        
        logger.info(f"✅ {len(all_keywords)} verifizierte Keywords extrahiert aus {len(verified)-2} Kategorien")
        
        return verified
    
    def _extract_numeric_specs(self, text: str) -> List[str]:
        """Extrahiert numerische Spezifikationen"""
        specs = []
        
        patterns = {
            'speicher': r'(\d+\s*(?:GB|MB|TB)(?:\s+[A-Z0-9]+)?)',
            'taktrate': r'(\d+\s*(?:MHz|GHz))',
            'auflösung': r'(\d{3,4}\s*[xX×]\s*\d{3,4})',
            'bildschirm': r'(\d+[.,]?\d*\s*(?:Zoll|"|inch))',
            'leistung': r'(\d+\s*(?:W|Watt|VA))',
            'gewicht': r'(\d+[.,]?\d*\s*(?:kg|g|Gramm))',
            'länge': r'(\d+\s*(?:cm|mm|m))',
        }
        
        for spec_type, pattern in patterns.items():
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                normalized = re.sub(r'\s+', ' ', match.strip())
                if normalized not in specs:
                    specs.append(normalized)
        
        return specs[:10]  # Max 10 numerische Specs
    
    def _extract_significant_words(self, product_name: str) -> List[str]:
        """Extrahiert bedeutsame Wörter aus Produktname"""
        # Bereinige Produktname
        name = product_name
        name = re.sub(r'\b(?:Art\.?|Artikel|EAN|MPN|SKU)\s*[:\-]?\s*\S+', '', name, flags=re.IGNORECASE)
        name = re.sub(r'\([^)]*\)', '', name)  # Entferne Klammern
        name = re.sub(r'[,;]', ' ', name)
        
        words = name.split()
        significant = []
        
        for word in words:
            # Filtere
            if (len(word) >= 3 and 
                word.lower() not in self.stopwords and
                not word.isdigit() and
                not re.match(r'^[\d\.,]+$', word)):
                
                # Bereinige Sonderzeichen am Ende
                word = re.sub(r'[^\w\-]+$', '', word)
                
                if word:
                    significant.append(word)
        
        return significant[:8]  # Max 8 Keywords aus Name
    
    def _generate_search_terms(self, verified: Dict[str, List[str]]) -> List[str]:
        """
        Generiert optimierte Suchterme für Suchindex
        Kombiniert Hersteller + Produkttyp + Serie für bessere Relevanz
        """
        search_terms = []
        
        # Basis-Kombinationen
        hersteller = verified.get('hersteller', [])
        produkttyp = verified.get('produkttyp', [])
        gpu_serie = verified.get('gpu_serie', [])
        cpu_serie = verified.get('cpu_serie', [])
        
        # Generiere sinnvolle Kombinationen
        for h in hersteller[:2]:  # Max 2 Hersteller
            for p in produkttyp[:2]:  # Max 2 Produkttypen
                search_terms.append(f"{h} {p}")
                
                # Mit GPU-Serie
                for gpu in gpu_serie[:2]:
                    search_terms.append(f"{h} {gpu}")
                    search_terms.append(f"{h} {p} {gpu}")
                
                # Mit CPU-Serie
                for cpu in cpu_serie[:2]:
                    search_terms.append(f"{h} {cpu}")
                    search_terms.append(f"{h} {p} {cpu}")
        
        # Füge einzelne wichtige Keywords hinzu
        for key in ['produktname_keywords', 'eigenschaft', 'farbe']:
            if key in verified:
                search_terms.extend(verified[key][:3])
        
        # Dedupliziere und normalisiere
        unique_terms = []
        seen = set()
        
        for term in search_terms:
            normalized = term.lower().strip()
            if normalized not in seen and len(normalized) >= 3:
                seen.add(normalized)
                unique_terms.append(term)
        
        return unique_terms[:20]  # Max 20 Suchterme
    
    def generate_seo_keywords(self, verified_keywords: Dict[str, List[str]]) -> str:
        """
        Generiert SEO-Keywords aus verifizierten Keywords
        NUR tatsächlich vorhandene Keywords, keine LLM-Generierung
        
        Args:
            verified_keywords: Output von extract_verified_keywords()
            
        Returns:
            Komma-getrennte Keywords für SEO (max. 10)
        """
        seo_keywords = []
        
        # Priorität: Hersteller, Produkttyp, Serie, Eigenschaften
        priority_order = [
            'hersteller', 'produkttyp', 'gpu_serie', 'cpu_serie',
            'eigenschaft', 'farbe', 'speichertyp', 'formfaktor'
        ]
        
        for category in priority_order:
            if category in verified_keywords:
                seo_keywords.extend(verified_keywords[category][:2])
                
                if len(seo_keywords) >= 10:
                    break
        
        # Ergänze mit Produktname-Keywords falls nötig
        if len(seo_keywords) < 8 and 'produktname_keywords' in verified_keywords:
            remaining = 10 - len(seo_keywords)
            seo_keywords.extend(verified_keywords['produktname_keywords'][:remaining])
        
        return ', '.join(seo_keywords[:10])
    
    def validate_keywords(self, keywords: str, product_info: str) -> str:
        """
        Validiert Keywords: Prüft ob sie im Produktkontext vorkommen
        Entfernt erfundene Keywords
        
        Args:
            keywords: Komma-getrennte Keywords (z.B. vom LLM generiert)
            product_info: Produktkontext
            
        Returns:
            Gefilterte Keywords (nur verifizierte)
        """
        keyword_list = [k.strip() for k in keywords.split(',')]
        verified = []
        
        product_lower = product_info.lower()
        
        for keyword in keyword_list:
            keyword_lower = keyword.lower()
            
            # Prüfe ob Keyword im Kontext vorkommt
            if keyword_lower in product_lower:
                verified.append(keyword)
            else:
                logger.debug(f"❌ Keyword '{keyword}' nicht im Kontext gefunden, entfernt")
        
        logger.info(f"Keyword-Validierung: {len(verified)}/{len(keyword_list)} verifiziert")
        
        return ', '.join(verified)
    
    def extract_keywords_with_llm(self, product_name: str, product_info: str) -> List[str]:
        """
        Extrahiert zusätzliche Keywords mit LLM (ergänzt Regex-Methode)
        
        Args:
            product_name: Produktname
            product_info: Produktinformationen
            
        Returns:
            Liste zusätzlicher Keywords die Regex übersehen hat
        """
        if not self.gemini_model:
            logger.debug("Kein Gemini-Modell verfügbar, überspringe LLM-Keyword-Extraktion")
            return []
        
        prompt = f"""Extrahiere wichtige SEO-Keywords aus diesem Produkt.

Produkt: {product_name}
Kontext: {product_info[:800]}

WICHTIG:
- NUR Keywords die WIRKLICH im Text vorkommen
- Fokus auf: Produkteigenschaften, Features, technische Begriffe
- KEINE generischen Begriffe wie "hochwertig", "günstig", "neu"
- KEINE Preise oder Verfügbarkeit

Format: Komma-getrennte Liste (max. 10 Keywords)
Beispiel: "Nano IPS, HDR400, FreeSync, 165Hz, höhenverstellbar"

Keywords:"""

        try:
            response = self.gemini_model.generate_content(
                prompt,
                generation_config={'temperature': 0.1, 'max_output_tokens': 200}
            )
            
            if not response.parts:
                logger.warning("Gemini blockiert bei Keyword-Extraktion")
                return []
            
            keywords_text = response.text.strip()
            keywords = [k.strip() for k in keywords_text.split(',') if k.strip()]
            
            # Validiere: Nur Keywords die im Context vorkommen
            verified_keywords = []
            context_lower = f"{product_name} {product_info}".lower()
            
            for kw in keywords[:10]:  # Max 10
                if len(kw) >= 3 and kw.lower() in context_lower:
                    verified_keywords.append(kw)
            
            logger.info(f"🤖 LLM-Keywords: {len(verified_keywords)} zusätzliche gefunden")
            return verified_keywords
            
        except Exception as e:
            logger.error(f"Fehler bei LLM-Keyword-Extraktion: {e}")
            return []


# Singleton-Instanz
keyword_extractor = VerifiedKeywordExtractor()
