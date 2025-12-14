"""
Web-Scraping Modul für Produktinformationen
"""
import asyncio
import aiohttp
from bs4 import BeautifulSoup
from typing import List, Dict
import logging
from urllib.parse import quote_plus, urljoin
from config import USER_AGENT, REQUEST_TIMEOUT, MAX_RESULTS_PER_SEARCH, GOOGLE_API_KEY, GOOGLE_CSE_ID, USE_GOOGLE_SEARCH, ENABLE_PDF_SEARCH
import json

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ProductScraper:
    """Klasse zum Scrapen von Produktinformationen aus dem Web"""
    
    def __init__(self):
        self.headers = {
            'User-Agent': USER_AGENT,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'de-DE,de;q=0.9,en-US;q=0.8,en;q=0.7',
        }
        self.pdf_processor = None
        if ENABLE_PDF_SEARCH:
            try:
                from pdf_processor import DocumentProcessor
                self.pdf_processor = DocumentProcessor()
                logger.info("Dokument-Verarbeitung aktiviert (PDF, DOC, DOCX, XLS, XLSX, PPT, PPTX)")
            except ImportError:
                logger.warning("pdf_processor nicht verfügbar - installiere Dokument-Bibliotheken")
    
    async def search_with_google(self, product_name: str) -> List[Dict[str, str]]:
        """
        Nutzt Google Custom Search API für hochwertige Suchergebnisse
        Erfordert GOOGLE_API_KEY und GOOGLE_CSE_ID in .env
        
        Optimiert die Suchanfrage automatisch für bessere Ergebnisse
        """
        if not USE_GOOGLE_SEARCH:
            logger.warning("Google Search nicht konfiguriert, nutze Fallback")
            return await self.search_with_predefined_sources(product_name)
        
        # Optimiere Suchanfrage - entferne zu spezifische technische Details
        search_query = self._optimize_search_query(product_name)
        
        url = "https://www.googleapis.com/customsearch/v1"
        params = {
            'key': GOOGLE_API_KEY,
            'cx': GOOGLE_CSE_ID,
            'q': search_query,
            'num': MAX_RESULTS_PER_SEARCH,
            'lr': 'lang_de'  # Bevorzuge deutsche Ergebnisse
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT)) as response:
                    if response.status == 200:
                        data = await response.json()
                        results = []
                        
                        for item in data.get('items', []):
                            results.append({
                                'title': item.get('title', ''),
                                'url': item.get('link', ''),
                                'snippet': item.get('snippet', '')
                            })
                        
                        if results:
                            logger.info(f"Google Search: {len(results)} Ergebnisse für '{search_query}'")
                            return results
                        else:
                            logger.warning(f"Google Search: 0 Ergebnisse für '{search_query}', versuche Fallback")
                            return await self.search_with_predefined_sources(product_name)
                    else:
                        logger.error(f"Google API Error: {response.status}")
                        return await self.search_with_predefined_sources(product_name)
        
        except Exception as e:
            logger.error(f"Google Search Fehler: {e}")
            return await self.search_with_predefined_sources(product_name)
    
    def _optimize_search_query(self, product_name: str) -> str:
        """
        Optimiert Produktnamen für bessere Google-Suchergebnisse
        Entfernt zu spezifische Details wie Artikel-IDs, EANs, etc.
        """
        import re
        
        # Entferne bekannte Muster
        query = product_name
        
        # Entferne "Artikel XXXXX"
        query = re.sub(r'\bArtikel\s+\d+', '', query, flags=re.IGNORECASE)
        
        # Entferne "EAN XXXXX"
        query = re.sub(r'\bEAN\s+[\d\s]+', '', query, flags=re.IGNORECASE)
        
        # Entferne "MPN XXXXX"
        query = re.sub(r'\bMPN\s+\S+', '', query, flags=re.IGNORECASE)
        
        # Entferne mehrfache Leerzeichen
        query = re.sub(r'\s+', ' ', query).strip()
        
        # Falls der Query zu kurz wird (< 3 Wörter), nutze Original
        if len(query.split()) < 3:
            logger.info(f"Optimierte Query zu kurz, nutze Original: '{product_name}'")
            return product_name
        
        logger.info(f"Optimierte Google Query: '{product_name}' → '{query}'")
        return query
    
    def _extract_manufacturer_and_model(self, product_name: str) -> Dict[str, str]:
        """
        Extrahiert Hersteller und Modellbezeichnung aus Produktnamen
        Für präzisere PDF-Suche nach Hersteller-Datenblättern
        
        Args:
            product_name: Vollständiger Produktname
            
        Returns:
            Dict mit 'manufacturer' und 'model'
        """
        import re
        
        # Bekannte Hersteller (case-insensitive)
        manufacturers = [
            # Grafikkarten / GPUs
            'NVIDIA', 'AMD', 'Intel', 'ASUS', 'MSI', 'Gigabyte', 'EVGA', 'Zotac', 
            'Palit', 'Gainward', 'PNY', 'Sapphire', 'PowerColor', 'XFX', 'ASRock',
            # CPUs
            'Intel', 'AMD', 'Qualcomm',
            # Mainboards
            'ASUS', 'MSI', 'Gigabyte', 'ASRock', 'EVGA', 'Biostar',
            # Speicher / RAM
            'Corsair', 'G.Skill', 'Kingston', 'Crucial', 'TeamGroup', 'Patriot',
            # SSDs / HDDs
            'Samsung', 'Western Digital', 'WD', 'Seagate', 'Crucial', 'Kingston', 
            'SanDisk', 'Corsair', 'Sabrent', 'SK Hynix',
            # Monitore
            'Samsung', 'LG', 'Dell', 'ASUS', 'Acer', 'BenQ', 'AOC', 'ViewSonic', 'HP',
            # Netzteile
            'Corsair', 'Seasonic', 'be quiet!', 'EVGA', 'Cooler Master', 'Thermaltake',
            # Kühlung
            'Noctua', 'be quiet!', 'Corsair', 'Cooler Master', 'Arctic', 'Thermaltake',
            # Peripherie
            'Logitech', 'Razer', 'SteelSeries', 'HyperX', 'Corsair', 'Roccat',
            # Sonstige
            'Apple', 'Lenovo', 'Sony', 'Canon', 'Nikon', 'Panasonic', 'Philips',
            'Bosch', 'Siemens', 'AEG', 'Miele', 'Electrolux', 'Whirlpool',
            'Victorinox', 'Leatherman', 'Gerber', 'Benchmade'
        ]
        
        manufacturer = None
        model = None
        
        # Suche Hersteller (case-insensitive)
        product_lower = product_name.lower()
        for mfr in manufacturers:
            if mfr.lower() in product_lower:
                manufacturer = mfr
                break
        
        # Extrahiere Modellbezeichnung
        if manufacturer:
            # Bereinige Produktnamen
            clean_name = product_name
            clean_name = re.sub(r'\bArtikel\s+\d+', '', clean_name, flags=re.IGNORECASE)
            clean_name = re.sub(r'\bEAN\s+[\d\s]+', '', clean_name, flags=re.IGNORECASE)
            clean_name = re.sub(r'\bMPN\s+\S+', '', clean_name, flags=re.IGNORECASE)
            
            # Entferne Hersteller aus Namen um Modell zu isolieren
            model_pattern = re.escape(manufacturer)
            parts = re.split(model_pattern, clean_name, flags=re.IGNORECASE)
            
            if len(parts) > 1:
                # Nehme Text NACH Herstellername
                model_text = parts[1].strip()
                # Entferne Sonderzeichen am Anfang/Ende
                model_text = re.sub(r'^[^a-zA-Z0-9]+|[^a-zA-Z0-9]+$', '', model_text)
                # Nehme erste 5 Wörter als Modell
                model_words = model_text.split()[:5]
                model = ' '.join(model_words) if model_words else None
        
        # Fallback: Nutze erste 3-5 Wörter wenn kein Hersteller erkannt
        if not manufacturer or not model:
            clean_name = re.sub(r'\bArtikel\s+\d+', '', product_name, flags=re.IGNORECASE)
            clean_name = re.sub(r'\bEAN\s+[\d\s]+', '', clean_name, flags=re.IGNORECASE)
            clean_name = re.sub(r'\s+', ' ', clean_name).strip()
            words = clean_name.split()
            
            if not manufacturer and len(words) > 0:
                manufacturer = words[0]  # Erstes Wort als Hersteller
            if not model and len(words) > 1:
                model = ' '.join(words[1:4])  # Wörter 2-4 als Modell
        
        result = {
            'manufacturer': manufacturer or '',
            'model': model or product_name
        }
        
        logger.debug(f"Extrahiert aus '{product_name}': Hersteller='{result['manufacturer']}', Modell='{result['model']}'")
        return result
    
    def _extract_product_keywords(self, product_name: str) -> List[str]:
        """
        Extrahiert relevante Keywords aus dem Produktnamen für Relevanzprüfung
        Entfernt Artikel-Nummern, EANs, etc.
        
        Args:
            product_name: Vollständiger Produktname
            
        Returns:
            Liste von relevanten Keywords (mind. 2 Zeichen)
        """
        import re
        
        # Entferne irrelevante Muster
        text = product_name
        text = re.sub(r'\bArtikel\s+\d+', '', text, flags=re.IGNORECASE)
        text = re.sub(r'\bEAN\s+[\d\s]+', '', text, flags=re.IGNORECASE)
        text = re.sub(r'\bMPN\s+\S+', '', text, flags=re.IGNORECASE)
        
        # Splitte in Wörter und filtere
        words = text.split()
        keywords = [w for w in words if len(w) >= 2 and not w.isdigit()]
        
        return keywords[:5]  # Max 5 Keywords
    
    async def search_documents_with_google(self, product_name: str) -> List[Dict[str, str]]:
        """
        Sucht gezielt nach Dokumenten (PDFs, Word, Excel, PowerPoint, etc.)
        Datenblätter, Handbücher, technische Spezifikationen
        
        Args:
            product_name: Name des Produkts
            
        Returns:
            Liste von Dicts mit 'url', 'title', 'filetype'
        """
        if not USE_GOOGLE_SEARCH:
            logger.warning("Google Search nicht konfiguriert - Dokument-Suche nicht möglich")
            return []
        
        # Extrahiere Hersteller und Modell für präzisere Suche
        extracted = self._extract_manufacturer_and_model(product_name)
        manufacturer = extracted['manufacturer']
        model = extracted['model']
        
        logger.info(f"PDF-Suche mit: Hersteller='{manufacturer}', Modell='{model}'")
        
        # NUR PDFs - andere Formate oft nicht relevant oder in falscher Sprache
        file_types = ['pdf']
        
        # Optimierte Suchbegriffe mit Hersteller + Modell
        document_queries = []
        
        if manufacturer and model:
            # Präzise Suche: Hersteller + Modell + Dokument-Typ
            document_queries = [
                f"{manufacturer} {model} datenblatt",
                f"{manufacturer} {model} datasheet",
                f"{manufacturer} {model} specifications",
                f"{manufacturer} {model} technische daten",
            ]
        else:
            # Fallback: Optimierte Suchanfrage
            search_query = self._optimize_search_query(product_name)
            document_queries = [
                f"{search_query} datenblatt",
                f"{search_query} technische daten",
                f"{search_query} datasheet",
                f"{search_query} specifications"
            ]
        
        documents = []
        
        # Suche nur nach PDFs
        for file_type in file_types:
            for query_term in document_queries[:3]:  # Erste 3 Suchbegriffe
                url = "https://www.googleapis.com/customsearch/v1"
                params = {
                    'key': GOOGLE_API_KEY,
                    'cx': GOOGLE_CSE_ID,
                    'q': f"{query_term} filetype:{file_type}",
                    'num': 2,  # Max 2 pro Query
                }
                
                try:
                    async with aiohttp.ClientSession() as session:
                        async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT)) as response:
                            if response.status == 200:
                                data = await response.json()
                                
                                for item in data.get('items', []):
                                    link = item.get('link', '')
                                    title = item.get('title', 'Unbekannt')
                                    snippet = item.get('snippet', '')
                                    
                                    # Relevanzprüfung: Ist der Titel/Snippet relevant zum Produktnamen?
                                    if link and link not in [d['url'] for d in documents]:
                                        # Extrahiere Hauptbegriffe aus Produktnamen (ohne Artikel-Nr, EAN, etc.)
                                        product_keywords = self._extract_product_keywords(product_name)
                                        
                                        # Prüfe ob mindestens 2 Keywords im Titel oder Snippet vorkommen
                                        title_lower = title.lower()
                                        snippet_lower = snippet.lower()
                                        matches = sum(1 for keyword in product_keywords if keyword.lower() in title_lower or keyword.lower() in snippet_lower)
                                        
                                        if matches >= 2 or len(product_keywords) <= 2:
                                            documents.append({
                                                'url': link,
                                                'title': title,
                                                'filetype': file_type
                                            })
                                            logger.info(f"{file_type.upper()} gefunden (relevanz: {matches}/{len(product_keywords)}): {title}")
                                        else:
                                            logger.debug(f"PDF übersprungen (zu wenig Relevanz {matches}/{len(product_keywords)}): {title}")
                            else:
                                logger.warning(f"Google Document Search Error: {response.status}")
                
                except Exception as e:
                    logger.error(f"Fehler bei Dokument-Suche ({file_type}): {e}")
                    continue
                
                # Kleine Pause zwischen Queries (API-Limitierung)
                await asyncio.sleep(0.3)
                
                # Stoppe wenn genug Dokumente gefunden
                if len(documents) >= 5:
                    break
            
            if len(documents) >= 5:
                break
        
        logger.info(f"Dokument-Suche: {len(documents)} Dokumente für '{product_name}' gefunden")
        return documents
    
    async def search_pdfs_with_google(self, product_name: str) -> List[str]:
        """
        Legacy-Methode - nutzt jetzt search_documents_with_google
        Bleibt für Rückwärtskompatibilität
        """
        docs = await self.search_documents_with_google(product_name)
        return [d['url'] for d in docs if d['filetype'] == 'pdf']
    
    async def search_with_predefined_sources(self, product_name: str) -> List[Dict[str, str]]:
        """
        Nutzt vordefinierte Quellen für Produktinformationen
        Schneller und zuverlässiger als Web-Scraping
        """
        results = []
        
        # Wikipedia
        wiki_search = product_name.replace(' ', '_')
        results.append({
            'title': f'{product_name} - Wikipedia',
            'url': f'https://de.wikipedia.org/wiki/{quote_plus(wiki_search)}',
            'snippet': 'Wikipedia Artikel'
        })
        
        # Alternative Wikipedia (EN)
        results.append({
            'title': f'{product_name} - Wikipedia (EN)',
            'url': f'https://en.wikipedia.org/wiki/{quote_plus(wiki_search)}',
            'snippet': 'Wikipedia Article (English)'
        })
        
        # Amazon Suche
        results.append({
            'title': f'{product_name} - Amazon',
            'url': f'https://www.amazon.de/s?k={quote_plus(product_name)}',
            'snippet': 'Amazon Produktsuche'
        })
        
        # Geizhals Preisvergleich
        results.append({
            'title': f'{product_name} - Geizhals Preisvergleich',
            'url': f'https://geizhals.de/?fs={quote_plus(product_name)}',
            'snippet': 'Preisvergleich und Bewertungen'
        })
        
        # Notebookcheck (für Tech-Produkte)
        results.append({
            'title': f'{product_name} - Notebookcheck',
            'url': f'https://www.notebookcheck.com/Search.5.0.html?q={quote_plus(product_name)}',
            'snippet': 'Tech Reviews und Tests'
        })
        
        logger.info(f"Predefined sources: {len(results)} URLs für '{product_name}'")
        return results[:MAX_RESULTS_PER_SEARCH]
    
    
    async def scrape_url(self, url: str) -> str:
        """
        Scraped den Textinhalt einer URL
        
        Args:
            url: Die zu scrapende URL
            
        Returns:
            Extrahierter Text
        """
        try:
            # Prüfe ob URL auf PDF zeigt
            if url.lower().endswith('.pdf'):
                logger.info(f"PDF-URL erkannt, überspringe HTML-Scraping: {url}")
                return f"PDF-Dokument: {url}"
            
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    url,
                    headers=self.headers,
                    timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT)
                ) as response:
                    # Prüfe Content-Type
                    content_type = response.headers.get('Content-Type', '').lower()
                    if 'pdf' in content_type:
                        logger.info(f"PDF Content-Type erkannt, überspringe HTML-Scraping: {url}")
                        return f"PDF-Dokument: {url}"
                    
                    html = await response.text()
            
            soup = BeautifulSoup(html, 'html.parser')
            
            # Entferne Scripts, Styles, etc.
            for script in soup(["script", "style", "nav", "footer", "header"]):
                script.decompose()
            
            # Extrahiere Text
            text = soup.get_text(separator=' ', strip=True)
            
            # Bereinige Text
            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            text = ' '.join(chunk for chunk in chunks if chunk)
            
            # Begrenze Textlänge
            max_chars = 5000
            if len(text) > max_chars:
                text = text[:max_chars]
            
            return text
            
        except UnicodeDecodeError as e:
            logger.warning(f"Unicode-Fehler beim Scrapen von {url} (vermutlich Binärdatei): {e}")
            return f"Binärdatei übersprungen: {url}"
        except Exception as e:
            logger.error(f"Fehler beim Scrapen von {url}: {e}")
            return ""
    
    async def search_and_scrape(self, product_name: str) -> List[Dict[str, str]]:
        """
        Sucht nach einem Produkt und scraped die gefundenen Seiten
        Inkludiert optional PDF-Suche wenn aktiviert
        
        Args:
            product_name: Name des Produkts
            
        Returns:
            Liste von Dicts mit 'title', 'url', 'content', 'source_type'
        """
        # Nutze Google Search API wenn verfügbar, sonst vordefinierte Quellen
        if USE_GOOGLE_SEARCH:
            search_results = await self.search_with_google(product_name)
        else:
            search_results = await self.search_with_predefined_sources(product_name)
        
        if not search_results:
            logger.warning(f"Keine Suchergebnisse für '{product_name}'")
            return []
        
        # Scrape die URLs parallel
        scraped_data = []
        tasks = []
        
        for result in search_results:
            tasks.append(self.scrape_url(result['url']))
        
        contents = await asyncio.gather(*tasks, return_exceptions=True)
        
        for result, content in zip(search_results, contents):
            if isinstance(content, Exception):
                logger.warning(f"Fehler beim Scrapen von {result['url']}: {content}")
                # Füge zumindest die Metadaten hinzu
                scraped_data.append({
                    'title': result['title'],
                    'url': result['url'],
                    'content': f"Titel: {result['title']}\nQuelle: {result['url']}\n{result.get('snippet', '')}",
                    'snippet': result.get('snippet', ''),
                    'source_type': 'web'
                })
                continue
            
            if content:
                scraped_data.append({
                    'title': result['title'],
                    'url': result['url'],
                    'content': content,
                    'snippet': result.get('snippet', ''),
                    'source_type': 'web'
                })
            else:
                # Wenn kein Content, nutze Snippet als Fallback
                scraped_data.append({
                    'title': result['title'],
                    'url': result['url'],
                    'content': f"Titel: {result['title']}\nQuelle: {result['url']}\n{result.get('snippet', 'Keine Beschreibung verfügbar')}",
                    'snippet': result.get('snippet', ''),
                    'source_type': 'web'
                })
        
        logger.info(f"Erfolgreich {len(scraped_data)} Seiten für '{product_name}' gescraped")
        
        # Dokument-Suche und -Verarbeitung (PDF, DOC, DOCX, XLS, XLSX, PPT, PPTX)
        if ENABLE_PDF_SEARCH and self.pdf_processor and USE_GOOGLE_SEARCH:
            try:
                # Suche nach Dokumenten mit neuer Multi-Format-Methode
                documents = await self.search_documents_with_google(product_name)
                
                if documents:
                    logger.info(f"Verarbeite {len(documents)} Dokumente...")
                    doc_results = await self.pdf_processor.process_multiple_documents(documents)
                    
                    # Füge Dokument-Inhalte zu scraped_data hinzu
                    for doc_data in doc_results:
                        filetype = doc_data['source_type'].upper()
                        scraped_data.append({
                            'title': f"{filetype}: {doc_data['filename']}",
                            'url': doc_data['url'],
                            'content': doc_data['text'],
                            'snippet': f"Hersteller-{filetype}: {doc_data['filename']}",
                            'source_type': doc_data['source_type']
                        })
                    
                    logger.info(f"{len(doc_results)} Dokumente erfolgreich verarbeitet und hinzugefügt")
            
            except Exception as e:
                logger.error(f"Fehler bei Dokument-Verarbeitung: {e}")
                # Fahre trotzdem mit Web-Ergebnissen fort
        
        return scraped_data


# Singleton-Instanz
scraper = ProductScraper()


async def search_product_info(product_name: str) -> List[Dict[str, str]]:
    """
    Haupt-Funktion zum Suchen von Produktinformationen
    
    Args:
        product_name: Name des Produkts
        
    Returns:
        Liste von Dicts mit Produktinformationen
    """
    return await scraper.search_and_scrape(product_name)
