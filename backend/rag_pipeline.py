"""
RAG Pipeline mit lokalem LLaMA-Modell oder Google Gemini
"""
from llama_cpp import Llama
from typing import List, Dict, Optional
import logging
import os
from config import (
    LLM_PROVIDER,
    LLM_MODEL_PATH,
    LLM_CONTEXT_SIZE,
    LLM_MAX_TOKENS,
    LLM_TEMPERATURE,
    LLM_TOP_P,
    SUMMARY_PROMPT_TEMPLATE,
    USE_GPU,
    GPU_LAYERS,
    GEMINI_API_KEY,
    GEMINI_MODEL
)
from vector_store import vector_db
from scraper import search_product_info, scraper

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Google Generative AI (optional)
try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False
    logger.warning("google-generativeai nicht installiert. Installiere mit: pip install google-generativeai")


class RAGPipeline:
    """RAG-Pipeline mit lokalem LLaMA-Modell oder Google Gemini"""
    
    def __init__(self):
        self.llm = None
        self.gemini_model = None
        self.provider = LLM_PROVIDER
        self.scraper = scraper  # Expose scraper für andere Module
        self._load_model()
    
    def _load_model(self):
        """Lädt das LLM-Modell (lokal oder Gemini)"""
        logger.info(f"🔧 LLM Provider: {self.provider}")
        
        if self.provider == "gemini":
            # Google Gemini API
            if not GEMINI_AVAILABLE:
                logger.error("google-generativeai nicht installiert!")
                logger.error("Installiere mit: pip install google-generativeai")
                return
            
            if not GEMINI_API_KEY:
                logger.error("GEMINI_API_KEY nicht gesetzt!")
                logger.error("Setze GEMINI_API_KEY in .env oder Umgebungsvariable")
                logger.error("API Key erstellen: https://aistudio.google.com/app/apikey")
                return
            
            try:
                genai.configure(api_key=GEMINI_API_KEY)
                self.gemini_model = genai.GenerativeModel(GEMINI_MODEL)
                logger.info(f"✅ Google Gemini geladen: {GEMINI_MODEL}")
            except Exception as e:
                logger.error(f"Fehler beim Laden von Gemini: {e}")
                self.gemini_model = None
        
        else:
            # Lokales GGUF-Modell
            if not os.path.exists(LLM_MODEL_PATH):
                logger.warning(f"LLM-Modell nicht gefunden unter: {LLM_MODEL_PATH}")
                logger.warning("Bitte laden Sie ein GGUF-Modell herunter (z.B. von https://huggingface.co/TheBloke)")
                logger.warning("Empfohlen: llama-2-7b-chat.Q4_K_M.gguf oder mistral-7b-instruct-v0.2.Q4_K_M.gguf")
                return
            
            try:
                logger.info(f"Lade LLM-Modell: {LLM_MODEL_PATH}")
                logger.info(f"GPU-Modus: {'Aktiviert' if USE_GPU else 'Deaktiviert'}, GPU Layers: {GPU_LAYERS if USE_GPU else 0}")
                
                self.llm = Llama(
                    model_path=LLM_MODEL_PATH,
                    n_ctx=LLM_CONTEXT_SIZE,
                    n_threads=4,  # CPU-Threads für CPU-Teile
                    n_gpu_layers=GPU_LAYERS if USE_GPU else 0,  # GPU-Beschleunigung
                    verbose=False
                )
                logger.info("✅ LLM-Modell erfolgreich geladen")
                if USE_GPU and GPU_LAYERS > 0:
                    logger.info(f"🚀 GPU-Beschleunigung aktiv: {GPU_LAYERS} Layers auf AMD GPU")
            except Exception as e:
                logger.error(f"Fehler beim Laden des LLM-Modells: {e}")
                self.llm = None
    
    def _format_context(self, retrieved_docs: List[Dict]) -> str:
        """
        Formatiert abgerufene Dokumente als Kontext
        
        Args:
            retrieved_docs: Liste von Dokumenten aus der Vektordatenbank
            
        Returns:
            Formatierter Kontext-String
        """
        if not retrieved_docs:
            return "Keine relevanten vorherigen Informationen verfügbar."
        
        context_parts = []
        for i, doc in enumerate(retrieved_docs, 1):
            metadata = doc.get('metadata', {})
            content = doc.get('content', '')
            
            context_parts.append(
                f"[Quelle {i}] {metadata.get('title', 'Unbekannt')}\n"
                f"URL: {metadata.get('url', 'N/A')}\n"
                f"{content[:500]}...\n"
            )
        
        return "\n".join(context_parts)
    
    def _format_new_info(self, scraped_data: List[Dict[str, str]]) -> str:
        """
        Formatiert neu gescrapte Informationen
        
        Args:
            scraped_data: Neu gescrapte Daten
            
        Returns:
            Formatierter String
        """
        if not scraped_data:
            return "Keine neuen Informationen gefunden."
        
        info_parts = []
        for i, data in enumerate(scraped_data[:3], 1):  # Limitiere auf Top 3
            info_parts.append(
                f"[Neue Quelle {i}] {data.get('title', 'Unbekannt')}\n"
                f"URL: {data.get('url', 'N/A')}\n"
                f"{data.get('content', '')[:800]}...\n"
            )
        
        return "\n".join(info_parts)
    
    def generate_summary(self, product_name: str, context: str, new_info: str) -> str:
        """
        Generiert eine Zusammenfassung mit dem LLM
        
        Args:
            product_name: Name des Produkts
            context: Kontext aus der Vektordatenbank
            new_info: Neue Informationen
            
        Returns:
            Generierte Zusammenfassung
        """
        if not self.llm:
            return self._fallback_summary(product_name, new_info)
        
        try:
            # Erstelle Prompt
            prompt = SUMMARY_PROMPT_TEMPLATE.format(
                product_name=product_name,
                context=context[:1000],  # Begrenze Kontext
                new_info=new_info[:2000]  # Begrenze neue Infos
            )
            
            logger.info(f"Generiere Zusammenfassung für '{product_name}'")
            
            # Generiere mit LLM
            response = self.llm(
                prompt,
                max_tokens=LLM_MAX_TOKENS,
                temperature=LLM_TEMPERATURE,
                top_p=LLM_TOP_P,
                stop=["User:", "Human:", "\n\n\n"],
                echo=False
            )
            
            summary = response['choices'][0]['text'].strip()
            logger.info("Zusammenfassung erfolgreich generiert")
            
            return summary
            
        except Exception as e:
            logger.error(f"Fehler bei der LLM-Generierung: {e}")
            return self._fallback_summary(product_name, new_info)
    
    def _fallback_summary(self, product_name: str, new_info: str) -> str:
        """
        Fallback-Zusammenfassung wenn LLM nicht verfügbar
        
        Args:
            product_name: Produktname
            new_info: Neue Informationen
            
        Returns:
            Einfache Zusammenfassung
        """
        summary = f"# Produktinformationen: {product_name}\n\n"
        summary += "**Hinweis**: LLM-Modell nicht geladen. Zeige Rohdaten.\n\n"
        summary += "## Gefundene Informationen:\n\n"
        summary += new_info[:1500]
        summary += "\n\n---\n"
        summary += "Bitte laden Sie ein LLM-Modell für bessere Zusammenfassungen."
        
        return summary
    
    async def process_product(self, product_name: str) -> str:
        """
        Haupt-Pipeline: Suche, RAG und Zusammenfassung
        
        Args:
            product_name: Name des Produkts
            
        Returns:
            Generierte Zusammenfassung
        """
        try:
            # 1. Suche im Web nach neuen Informationen
            logger.info(f"Starte Informationssuche für: {product_name}")
            scraped_data = await search_product_info(product_name)
            
            if not scraped_data:
                return f"Keine Informationen für '{product_name}' gefunden. Bitte versuchen Sie es mit einem anderen Produktnamen."
            
            # 2. Speichere neue Informationen in Vektordatenbank
            logger.info("Speichere neue Informationen in Vektordatenbank")
            vector_db.add_documents(scraped_data, product_name)
            
            # 3. Rufe relevanten Kontext aus Vektordatenbank ab
            logger.info("Rufe relevanten Kontext ab")
            retrieved_docs = vector_db.query(
                query_text=f"{product_name} features specifications price reviews",
                product_name=product_name,
                n_results=3
            )
            
            # 4. Formatiere Daten
            context = self._format_context(retrieved_docs)
            new_info = self._format_new_info(scraped_data)
            
            # 5. Generiere Zusammenfassung mit LLM
            summary = self.generate_summary(product_name, context, new_info)
            
            return summary
            
        except Exception as e:
            logger.error(f"Fehler in der RAG-Pipeline: {e}")
            return f"Ein Fehler ist aufgetreten: {str(e)}"


# Singleton-Instanz
rag_pipeline = RAGPipeline()
