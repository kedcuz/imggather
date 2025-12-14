"""
Vektor-Datenbank Manager für RAG
"""
import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer
from typing import List, Dict, Optional
import logging
import hashlib
from config import (
    CHROMA_DB_DIR, 
    EMBEDDING_MODEL, 
    CHROMA_COLLECTION_NAME,
    TOP_K_RESULTS
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class VectorDatabase:
    """Verwaltet die ChromaDB-Vektordatenbank für RAG"""
    
    def __init__(self):
        self.embedding_model = None
        self.client = None
        self.collection = None
        self._initialize()
    
    def _initialize(self):
        """Initialisiert Embedding-Modell und ChromaDB"""
        try:
            # Lade Embedding-Modell
            logger.info(f"Lade Embedding-Modell: {EMBEDDING_MODEL}")
            self.embedding_model = SentenceTransformer(EMBEDDING_MODEL)
            
            # Initialisiere ChromaDB
            self.client = chromadb.PersistentClient(
                path=str(CHROMA_DB_DIR),
                settings=Settings(
                    anonymized_telemetry=False,
                    allow_reset=True
                )
            )
            
            # Hole oder erstelle Collection
            self.collection = self.client.get_or_create_collection(
                name=CHROMA_COLLECTION_NAME,
                metadata={"description": "Produktinformationen für RAG"}
            )
            
            logger.info(f"ChromaDB initialisiert. Collection '{CHROMA_COLLECTION_NAME}' hat {self.collection.count()} Dokumente")
            
        except Exception as e:
            logger.error(f"Fehler bei der Initialisierung der Vektordatenbank: {e}")
            raise
    
    def _generate_embedding(self, text: str) -> List[float]:
        """
        Generiert Embedding für einen Text
        
        Args:
            text: Eingabetext
            
        Returns:
            Embedding-Vektor
        """
        embedding = self.embedding_model.encode(text, convert_to_numpy=True)
        return embedding.tolist()
    
    def _generate_id(self, text: str, metadata: Dict) -> str:
        """
        Generiert eine eindeutige ID basierend auf Text und Metadaten
        
        Args:
            text: Dokumenttext
            metadata: Metadaten
            
        Returns:
            Hash-basierte ID
        """
        content = f"{text}_{metadata.get('url', '')}_{metadata.get('product_name', '')}"
        return hashlib.md5(content.encode()).hexdigest()
    
    def add_documents(self, documents: List[Dict[str, str]], product_name: str):
        """
        Fügt Dokumente zur Vektordatenbank hinzu
        
        Args:
            documents: Liste von Dicts mit 'title', 'url', 'content'
            product_name: Name des Produkts
        """
        if not documents:
            logger.warning("Keine Dokumente zum Hinzufügen")
            return
        
        try:
            ids = []
            embeddings = []
            metadatas = []
            texts = []
            
            for doc in documents:
                content = doc.get('content', '')
                if not content:
                    continue
                
                # Intelligentes Chunking: PDFs größer, Web kleiner
                source_type = doc.get('source_type', 'web')
                if source_type == 'pdf':
                    # PDFs: Größere Chunks für zusammenhängenden Kontext
                    chunks = self._chunk_text(content, chunk_size=1000, overlap=100)
                else:
                    # Web: Kleinere Chunks für präzisere Suche
                    chunks = self._chunk_text(content, chunk_size=500, overlap=50)
                
                for i, chunk in enumerate(chunks):
                    metadata = {
                        'product_name': product_name,
                        'title': doc.get('title', ''),
                        'url': doc.get('url', ''),
                        'source_type': doc.get('source_type', 'web'),  # pdf | web
                        'chunk_index': i,
                        'total_chunks': len(chunks)
                    }
                    
                    doc_id = self._generate_id(chunk, metadata)
                    
                    # Prüfe ob Dokument bereits existiert
                    try:
                        existing = self.collection.get(ids=[doc_id])
                        if existing['ids']:
                            logger.debug(f"Dokument {doc_id} existiert bereits, überspringe")
                            continue
                    except:
                        pass
                    
                    embedding = self._generate_embedding(chunk)
                    
                    ids.append(doc_id)
                    embeddings.append(embedding)
                    metadatas.append(metadata)
                    texts.append(chunk)
            
            if ids:
                self.collection.add(
                    ids=ids,
                    embeddings=embeddings,
                    metadatas=metadatas,
                    documents=texts
                )
                logger.info(f"{len(ids)} neue Dokument-Chunks für '{product_name}' hinzugefügt")
            else:
                logger.info("Alle Dokumente bereits in der Datenbank vorhanden")
                
        except Exception as e:
            logger.error(f"Fehler beim Hinzufügen von Dokumenten: {e}")
            raise
    
    def _chunk_text(self, text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
        """
        Teilt Text in überlappende Chunks
        
        Args:
            text: Zu teilender Text
            chunk_size: Größe der Chunks in Zeichen
            overlap: Überlappung zwischen Chunks
            
        Returns:
            Liste von Text-Chunks
        """
        words = text.split()
        chunks = []
        
        # Konvertiere chunk_size von Zeichen zu ungefähre Anzahl Wörter
        avg_word_length = 5
        words_per_chunk = chunk_size // avg_word_length
        overlap_words = overlap // avg_word_length
        
        for i in range(0, len(words), words_per_chunk - overlap_words):
            chunk = ' '.join(words[i:i + words_per_chunk])
            if chunk:
                chunks.append(chunk)
        
        return chunks if chunks else [text]
    
    def query(self, query_text: str, product_name: Optional[str] = None, 
              n_results: int = TOP_K_RESULTS) -> List[Dict]:
        """
        Sucht ähnliche Dokumente in der Vektordatenbank
        PRIORISIERUNG: PDFs > Web (PDFs haben höhere Qualität)
        
        Args:
            query_text: Suchanfrage
            product_name: Optional: Filter nach Produktname
            n_results: Anzahl der Ergebnisse
            
        Returns:
            Liste von relevanten Dokumenten mit Metadaten (PDFs zuerst)
        """
        try:
            query_embedding = self._generate_embedding(query_text)
            
            # Strategie: Suche MEHR Ergebnisse, filtere dann
            search_results = n_results * 2  # Doppelte Anzahl für Filterung
            
            # Query mit optionalem Filter
            where_filter = {"product_name": product_name} if product_name else None
            
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=search_results,
                where=where_filter
            )
            
            # Formatiere und priorisiere Ergebnisse
            pdf_results = []
            web_results = []
            
            if results['documents'] and results['documents'][0]:
                for i, doc in enumerate(results['documents'][0]):
                    result = {
                        'content': doc,
                        'metadata': results['metadatas'][0][i] if results['metadatas'] else {},
                        'distance': results['distances'][0][i] if results['distances'] else None
                    }
                    
                    # Separiere nach Quellentyp
                    source_type = result['metadata'].get('source_type', 'web')
                    if source_type == 'pdf':
                        pdf_results.append(result)
                    else:
                        web_results.append(result)
            
            # Kombiniere: PDFs zuerst, dann Web (bis n_results erreicht)
            formatted_results = pdf_results + web_results
            formatted_results = formatted_results[:n_results]
            
            pdf_count = sum(1 for r in formatted_results if r['metadata'].get('source_type') == 'pdf')
            web_count = len(formatted_results) - pdf_count
            
            logger.info(f"Query '{query_text}': {len(formatted_results)} Ergebnisse (PDFs: {pdf_count}, Web: {web_count})")
            return formatted_results
            
        except Exception as e:
            logger.error(f"Fehler bei der Datenbankabfrage: {e}")
            return []
    
    def get_stats(self) -> Dict:
        """
        Gibt Statistiken über die Datenbank zurück
        
        Returns:
            Dict mit Statistiken
        """
        try:
            count = self.collection.count()
            return {
                'total_documents': count,
                'collection_name': CHROMA_COLLECTION_NAME,
                'embedding_model': EMBEDDING_MODEL
            }
        except Exception as e:
            logger.error(f"Fehler beim Abrufen der Statistiken: {e}")
            return {}


# Singleton-Instanz
vector_db = VectorDatabase()
