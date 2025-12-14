"""
Dokument-Verarbeitungsmodul für Hersteller-Dokumentationen
Unterstützt: PDF, DOC, DOCX, XLS, XLSX, PPT, PPTX
"""
import logging
import aiohttp
import asyncio
from pathlib import Path
from typing import List, Dict, Optional
import hashlib
from config import DATA_DIR, REQUEST_TIMEOUT, USER_AGENT, MAX_PDF_SIZE_MB

# Document Libraries
try:
    import PyPDF2
    import pdfplumber
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False
    logging.warning("PDF-Bibliotheken nicht installiert. Führe aus: pip install pypdf2 pdfplumber")

try:
    import docx  # python-docx für Word-Dokumente
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False
    logging.warning("python-docx nicht installiert. Führe aus: pip install python-docx")

try:
    import openpyxl  # für Excel
    XLSX_AVAILABLE = True
except ImportError:
    XLSX_AVAILABLE = False
    logging.warning("openpyxl nicht installiert. Führe aus: pip install openpyxl")

try:
    from pptx import Presentation  # python-pptx für PowerPoint
    PPTX_AVAILABLE = True
except ImportError:
    PPTX_AVAILABLE = False
    logging.warning("python-pptx nicht installiert. Führe aus: pip install python-pptx")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DOC_DIR = DATA_DIR / "documents"


class DocumentProcessor:
    """Klasse zum Herunterladen und Verarbeiten verschiedener Dokumenttypen"""
    
    def __init__(self):
        self.doc_dir = DOC_DIR
        self.doc_dir.mkdir(exist_ok=True)
        self.headers = {
            'User-Agent': USER_AGENT,
            'Accept': 'application/pdf,application/msword,application/vnd.openxmlformats-officedocument.*,*/*'
        }
    
    def _get_doc_filename(self, url: str, filetype: str) -> str:
        """Generiert eindeutigen Dateinamen basierend auf URL und Typ"""
        url_hash = hashlib.md5(url.encode()).hexdigest()[:8]
        # Extrahiere Dateinamen aus URL wenn möglich
        original_name = url.split('/')[-1].split('?')[0]
        if original_name.endswith(f'.{filetype}'):
            return f"{url_hash}_{original_name}"
        return f"{url_hash}.{filetype}"
    
    async def download_document(self, url: str, filetype: str) -> Optional[Path]:
        """
        Lädt Dokument von URL herunter (PDF, DOC, DOCX, XLS, XLSX, PPT, PPTX)
        
        Args:
            url: Dokument-URL
            filetype: Dateityp (pdf, doc, docx, xls, xlsx, ppt, pptx)
            
        Returns:
            Pfad zur heruntergeladenen Datei oder None bei Fehler
        """
        try:
            filename = self._get_doc_filename(url, filetype)
            filepath = self.doc_dir / filename
            
            # Wenn bereits heruntergeladen, nutze Cache
            if filepath.exists():
                logger.info(f"Dokument bereits vorhanden: {filename}")
                return filepath
            
            # Content-Type Mapping
            content_types = {
                'pdf': ['application/pdf', 'application/x-pdf'],
                'doc': ['application/msword'],
                'docx': ['application/vnd.openxmlformats-officedocument.wordprocessingml.document'],
                'xls': ['application/vnd.ms-excel'],
                'xlsx': ['application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'],
                'ppt': ['application/vnd.ms-powerpoint'],
                'pptx': ['application/vnd.openxmlformats-officedocument.presentationml.presentation']
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    url,
                    headers=self.headers,
                    timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT * 3)
                ) as response:
                    if response.status != 200:
                        logger.error(f"Dokument-Download fehlgeschlagen: {url} (Status: {response.status})")
                        return None
                    
                    # Prüfe Content-Type (locker, da viele Server falsche Types senden)
                    content_type = response.headers.get('Content-Type', '').lower()
                    expected_types = content_types.get(filetype, [])
                    
                    # Akzeptiere auch wenn URL-Endung stimmt (viele Server senden generic types)
                    type_ok = any(t in content_type for t in expected_types) or url.lower().endswith(f'.{filetype}')
                    
                    if not type_ok and content_type and 'octet-stream' not in content_type:
                        logger.warning(f"Unerwarteter Content-Type für {filetype}: {content_type} - versuche trotzdem...")
                    
                    # Prüfe Dateigröße
                    content_length = response.headers.get('Content-Length')
                    if content_length:
                        size_mb = int(content_length) / (1024 * 1024)
                        if size_mb > MAX_PDF_SIZE_MB:
                            logger.warning(f"Dokument zu groß: {size_mb:.1f}MB > {MAX_PDF_SIZE_MB}MB")
                            return None
                    
                    # Lade Dokument herunter
                    content = await response.read()
                    filepath.write_bytes(content)
                    logger.info(f"Dokument heruntergeladen: {filename} ({len(content) / 1024:.1f}KB)")
                    return filepath
                    
        except asyncio.TimeoutError:
            logger.error(f"Timeout beim Dokument-Download: {url}")
            return None
        except Exception as e:
            logger.error(f"Fehler beim Dokument-Download von {url}: {e}")
            return None
    
    # ==================== PDF EXTRACTION ====================
    
    def extract_text_pypdf2(self, pdf_path: Path) -> str:
        """Extrahiert Text mit PyPDF2 (Fallback-Methode)"""
        if not PDF_AVAILABLE:
            return ""
        try:
            text_parts = []
            with open(pdf_path, 'rb') as file:
                reader = PyPDF2.PdfReader(file)
                for page_num, page in enumerate(reader.pages):
                    try:
                        text = page.extract_text()
                        if text.strip():
                            text_parts.append(text)
                    except Exception as e:
                        logger.warning(f"Seite {page_num} konnte nicht gelesen werden: {e}")
                        continue
            
            full_text = '\n\n'.join(text_parts)
            logger.info(f"PyPDF2: {len(full_text)} Zeichen extrahiert")
            return full_text
            
        except Exception as e:
            logger.error(f"PyPDF2-Extraktion fehlgeschlagen: {e}")
            return ""
    
    def extract_text_pdfplumber(self, pdf_path: Path) -> str:
        """Extrahiert Text mit pdfplumber (bessere Qualität)"""
        if not PDF_AVAILABLE:
            return ""
        try:
            text_parts = []
            with pdfplumber.open(pdf_path) as pdf:
                for page_num, page in enumerate(pdf.pages):
                    try:
                        text = page.extract_text()
                        if text and text.strip():
                            text_parts.append(text)
                        
                        # Extrahiere auch Tabellen
                        tables = page.extract_tables()
                        for table in tables:
                            table_text = '\n'.join([' | '.join([str(cell) if cell else '' for cell in row]) for row in table])
                            if table_text.strip():
                                text_parts.append(f"\n[TABELLE]\n{table_text}\n[/TABELLE]\n")
                    
                    except Exception as e:
                        logger.warning(f"Seite {page_num} konnte nicht gelesen werden: {e}")
                        continue
            
            full_text = '\n\n'.join(text_parts)
            logger.info(f"pdfplumber: {len(full_text)} Zeichen extrahiert")
            return full_text
            
        except Exception as e:
            logger.error(f"pdfplumber-Extraktion fehlgeschlagen: {e}")
            return ""
    
    def extract_text_from_pdf(self, filepath: Path) -> str:
        """Extrahiert Text aus PDF mit pdfplumber + PyPDF2 Fallback"""
        # Versuche zuerst pdfplumber (bessere Qualität)
        text = self.extract_text_pdfplumber(filepath)
        
        # Fallback zu PyPDF2 wenn pdfplumber fehlschlägt
        if not text or len(text) < 100:
            logger.info("pdfplumber erfolglos, versuche PyPDF2...")
            text = self.extract_text_pypdf2(filepath)
        
        return text
    
    # ==================== WORD EXTRACTION ====================
    
    def extract_text_from_docx(self, filepath: Path) -> str:
        """Extrahiert Text aus DOCX mit python-docx"""
        if not DOCX_AVAILABLE:
            logger.warning(f"python-docx nicht verfügbar, überspringe {filepath.name}")
            return ""
        
        try:
            doc = docx.Document(filepath)
            text_parts = []
            
            # Extrahiere Paragraphen
            for para in doc.paragraphs:
                if para.text.strip():
                    text_parts.append(para.text)
            
            # Extrahiere Tabellen
            for table in doc.tables:
                table_text = []
                for row in table.rows:
                    row_text = ' | '.join([cell.text.strip() for cell in row.cells])
                    if row_text.strip():
                        table_text.append(row_text)
                if table_text:
                    text_parts.append(f"\n[TABELLE]\n" + '\n'.join(table_text) + "\n[/TABELLE]\n")
            
            full_text = '\n\n'.join(text_parts)
            logger.info(f"python-docx: {len(full_text)} Zeichen extrahiert")
            return full_text
            
        except Exception as e:
            logger.error(f"DOCX-Extraktion fehlgeschlagen: {e}")
            return ""
    
    def extract_text_from_doc(self, filepath: Path) -> str:
        """DOC-Dateien werden als DOCX behandelt (moderne Versionen unterstützen beide)"""
        return self.extract_text_from_docx(filepath)
    
    # ==================== EXCEL EXTRACTION ====================
    
    def extract_text_from_xlsx(self, filepath: Path) -> str:
        """Extrahiert Text aus XLSX mit openpyxl"""
        if not XLSX_AVAILABLE:
            logger.warning(f"openpyxl nicht verfügbar, überspringe {filepath.name}")
            return ""
        
        try:
            wb = openpyxl.load_workbook(filepath, data_only=True)
            text_parts = []
            
            for sheet_name in wb.sheetnames:
                sheet = wb[sheet_name]
                text_parts.append(f"\n[TABELLE: {sheet_name}]")
                
                for row in sheet.iter_rows(values_only=True):
                    # Filtere leere Zeilen
                    row_values = [str(cell) if cell is not None else '' for cell in row]
                    row_text = ' | '.join(row_values)
                    if row_text.strip() and row_text.strip() != '|' * len(row):
                        text_parts.append(row_text)
                
                text_parts.append("[/TABELLE]\n")
            
            full_text = '\n'.join(text_parts)
            logger.info(f"openpyxl: {len(full_text)} Zeichen extrahiert")
            return full_text
            
        except Exception as e:
            logger.error(f"XLSX-Extraktion fehlgeschlagen: {e}")
            return ""
    
    def extract_text_from_xls(self, filepath: Path) -> str:
        """XLS-Dateien werden als XLSX behandelt (openpyxl unterstützt beide)"""
        return self.extract_text_from_xlsx(filepath)
    
    # ==================== POWERPOINT EXTRACTION ====================
    
    def extract_text_from_pptx(self, filepath: Path) -> str:
        """Extrahiert Text aus PPTX mit python-pptx"""
        if not PPTX_AVAILABLE:
            logger.warning(f"python-pptx nicht verfügbar, überspringe {filepath.name}")
            return ""
        
        try:
            prs = Presentation(filepath)
            text_parts = []
            
            for slide_num, slide in enumerate(prs.slides, 1):
                text_parts.append(f"\n[FOLIE {slide_num}]")
                
                for shape in slide.shapes:
                    if hasattr(shape, "text") and shape.text.strip():
                        text_parts.append(shape.text)
                    
                    # Extrahiere Tabellen
                    if shape.has_table:
                        table = shape.table
                        table_text = []
                        for row in table.rows:
                            row_text = ' | '.join([cell.text.strip() for cell in row.cells])
                            if row_text.strip():
                                table_text.append(row_text)
                        if table_text:
                            text_parts.append("[TABELLE]\n" + '\n'.join(table_text) + "\n[/TABELLE]")
                
                text_parts.append("[/FOLIE]\n")
            
            full_text = '\n\n'.join(text_parts)
            logger.info(f"python-pptx: {len(full_text)} Zeichen extrahiert")
            return full_text
            
        except Exception as e:
            logger.error(f"PPTX-Extraktion fehlgeschlagen: {e}")
            return ""
    
    def extract_text_from_ppt(self, filepath: Path) -> str:
        """PPT-Dateien werden als PPTX behandelt (moderne Versionen unterstützen beide)"""
        return self.extract_text_from_pptx(filepath)
    
    # ==================== UNIFIED EXTRACTION ====================
    
    def extract_text(self, filepath: Path, filetype: str) -> str:
        """
        Extrahiert Text aus Dokument (PDF, DOC, DOCX, XLS, XLSX, PPT, PPTX)
        
        Args:
            filepath: Pfad zur Datei
            filetype: Dateityp (pdf, doc, docx, xls, xlsx, ppt, pptx)
            
        Returns:
            Extrahierter Text
        """
        if not filepath.exists():
            logger.error(f"Datei nicht gefunden: {filepath}")
            return ""
        
        # Extraktions-Dispatcher
        extractors = {
            'pdf': self.extract_text_from_pdf,
            'doc': self.extract_text_from_doc,
            'docx': self.extract_text_from_docx,
            'xls': self.extract_text_from_xls,
            'xlsx': self.extract_text_from_xlsx,
            'ppt': self.extract_text_from_ppt,
            'pptx': self.extract_text_from_pptx
        }
        
        extractor = extractors.get(filetype.lower())
        if not extractor:
            logger.error(f"Unbekannter Dateityp: {filetype}")
            return ""
        
        text = extractor(filepath)
        
        # Bereinige Text
        if text:
            # Entferne übermäßige Leerzeilen
            lines = [line.strip() for line in text.split('\n')]
            text = '\n'.join(line for line in lines if line)
            
            # Begrenze Textlänge für bessere Verarbeitung
            max_chars = 50000
            if len(text) > max_chars:
                logger.warning(f"Text zu lang ({len(text)} Zeichen), kürze auf {max_chars}")
                text = text[:max_chars] + "\n\n[... Text gekürzt ...]"
        
        return text
    
    async def process_document(self, url: str, filetype: str) -> Optional[Dict[str, str]]:
        """
        Lädt Dokument herunter und extrahiert Text
        
        Args:
            url: Dokument-URL
            filetype: Dateityp (pdf, doc, docx, xls, xlsx, ppt, pptx)
            
        Returns:
            Dict mit 'url', 'filename', 'text', 'source_type' oder None bei Fehler
        """
        # Download
        filepath = await self.download_document(url, filetype)
        if not filepath:
            return None
        
        # Text-Extraktion (blockierend, daher in Executor)
        loop = asyncio.get_event_loop()
        text = await loop.run_in_executor(None, self.extract_text, filepath, filetype)
        
        if not text:
            logger.warning(f"Kein Text aus {filetype.upper()} extrahiert: {url}")
            return None
        
        return {
            'url': url,
            'filename': filepath.name,
            'text': text,
            'source_type': filetype
        }
    
    async def process_multiple_documents(self, documents: List[Dict[str, str]]) -> List[Dict[str, str]]:
        """
        Verarbeitet mehrere Dokumente parallel
        
        Args:
            documents: Liste von Dicts mit 'url' und 'filetype' Keys
            
        Returns:
            Liste von Ergebnissen (nur erfolgreiche)
        """
        tasks = [self.process_document(doc['url'], doc['filetype']) for doc in documents]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Filtere erfolgreiche Ergebnisse
        successful = []
        for i, result in enumerate(results):
            if isinstance(result, dict) and result is not None:
                successful.append(result)
            elif isinstance(result, Exception):
                logger.error(f"Dokument-Verarbeitung fehlgeschlagen für {documents[i]['url']}: {result}")
        
        logger.info(f"{len(successful)}/{len(documents)} Dokumente erfolgreich verarbeitet")
        return successful
    
    # ==================== LEGACY COMPATIBILITY ====================
    
    async def download_pdf(self, url: str) -> Optional[Path]:
        """Legacy: Nutzt download_document mit filetype='pdf'"""
        return await self.download_document(url, 'pdf')
    
    async def process_pdf(self, url: str) -> Optional[Dict[str, str]]:
        """Legacy: Nutzt process_document mit filetype='pdf'"""
        return await self.process_document(url, 'pdf')
    
    async def process_multiple_pdfs(self, urls: List[str]) -> List[Dict[str, str]]:
        """Legacy: Konvertiert URLs zu Dokument-Dicts"""
        documents = [{'url': url, 'filetype': 'pdf'} for url in urls]
        return await self.process_multiple_documents(documents)


# Legacy Alias
PDFProcessor = DocumentProcessor
