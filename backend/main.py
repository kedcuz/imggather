from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
import uvicorn
import logging
from rag_pipeline import rag_pipeline
from vector_store import vector_db
from webshop_generator import WebshopTextGenerator, evaluate_text_quality
from feedback_system import feedback_system
from text_history import text_history
from typing import Optional, List

# Logging konfigurieren
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Produkt-Informations-Assistent", version="1.0.0")

# Initialisiere Webshop-Generator mit dem konfigurierten LLM-Provider
webshop_generator = WebshopTextGenerator(
    llm=rag_pipeline.llm,
    gemini_model=rag_pipeline.gemini_model,
    provider=rag_pipeline.provider
)


class ProductRequest(BaseModel):
    product_name: str


class WebshopRequest(BaseModel):
    product_name: str
    style: str = "professional"  # professional | casual | technical | marketing


class FeedbackRequest(BaseModel):
    product_name: str
    generated_text: str
    rating: Optional[int] = None  # 1-5 (Legacy, optional)
    user_comment: Optional[str] = None
    improved_version: Optional[str] = None
    # Neue strukturierte Bewertungskriterien
    grammatik_score: Optional[int] = None  # 1-5
    struktur_score: Optional[int] = None  # 1-5
    fab_format_score: Optional[int] = None  # 1-5
    sprache_score: Optional[int] = None  # 1-5
    regelkonformitaet_score: Optional[int] = None  # 1-5
    # Kategorische Flags
    enthaelt_preise: Optional[bool] = None
    enthaelt_urls: Optional[bool] = None
    hat_nummerierungen: Optional[bool] = None
    ist_fliesstext: Optional[bool] = None
    korrekte_satzanzahl: Optional[bool] = None


class ProductResponse(BaseModel):
    summary: str


class WebshopResponse(BaseModel):
    description: str  # Fließtext Produktbeschreibung
    technical_specs: dict  # Strukturierte technische Daten als JSON
    seo_title: str
    seo_description: str
    seo_keywords: str
    # Automatische Qualitätsbewertung
    auto_quality_score: Optional[float] = None
    auto_evaluation: Optional[dict] = None


class FeedbackResponse(BaseModel):
    message: str
    feedback_id: str


class StatsResponse(BaseModel):
    total_documents: int
    collection_name: str
    embedding_model: str
    feedback_stats: dict


class TextHistoryItem(BaseModel):
    id: str
    timestamp: str
    product_name: str
    generated_text: str
    style: str
    seo_title: str
    seo_description: str
    seo_keywords: str
    rating: Optional[int] = None
    user_comment: Optional[str] = None


class RateHistoryRequest(BaseModel):
    text_id: str
    rating: int
    comment: Optional[str] = None


@app.get("/")
def read_root():
    """Haupt-Endpunkt - liefert die Webshop-HTML"""
    return FileResponse("../frontend/webshop.html")


@app.post("/process-product", response_model=ProductResponse)
async def process_product_endpoint(request: ProductRequest):
    """
    Hauptendpunkt: Verarbeitet Produktanfragen mit RAG-Pipeline
    
    1. Sucht online nach Produktinformationen
    2. Speichert Informationen in Vektordatenbank
    3. Nutzt RAG mit lokalem LLM für Zusammenfassung
    """
    product_name = request.product_name.strip()
    
    if not product_name:
        raise HTTPException(status_code=400, detail="Produktname darf nicht leer sein.")
    
    logger.info(f"Anfrage für Produkt erhalten: {product_name}")
    
    try:
        # Verarbeite mit RAG-Pipeline
        summary = await rag_pipeline.process_product(product_name)
        
        logger.info(f"Zusammenfassung für '{product_name}' erfolgreich generiert")
        return ProductResponse(summary=summary)
        
    except Exception as e:
        logger.error(f"Fehler bei der Verarbeitung von '{product_name}': {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Fehler bei der Verarbeitung: {str(e)}"
        )


@app.get("/stats", response_model=StatsResponse)
async def get_stats():
    """
    Gibt Statistiken über die Vektordatenbank und Feedback zurück
    """
    try:
        stats = vector_db.get_stats()
        feedback_stats = feedback_system.get_feedback_stats()
        stats['feedback_stats'] = feedback_stats
        return StatsResponse(**stats)
    except Exception as e:
        logger.error(f"Fehler beim Abrufen der Statistiken: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/generate-webshop-text", response_model=WebshopResponse)
async def generate_webshop_text(request: WebshopRequest):
    """
    Generiert Webshop-optimierte Produktbeschreibung
    
    Styles:
    - professional: Professionell und sachlich
    - casual: Locker und freundlich
    - technical: Detailliert mit allen Specs
    - marketing: Verkaufsorientiert und emotional
    """
    product_name = request.product_name.strip()
    
    if not product_name:
        raise HTTPException(status_code=400, detail="Produktname darf nicht leer sein.")
    
    logger.info(f"Webshop-Text Anfrage: {product_name} (Style: {request.style})")
    
    try:
        # 1. Sammle Produktinformationen
        scraped_data = await rag_pipeline.scraper.search_and_scrape(product_name)
        
        if not scraped_data:
            raise HTTPException(
                status_code=404,
                detail=f"Keine Informationen für '{product_name}' gefunden."
            )
        
        # 2. Speichere in Vektordatenbank
        vector_db.add_documents(scraped_data, product_name)
        
        # 3. Hole relevanten Kontext
        retrieved_docs = vector_db.query(
            query_text=f"{product_name} features specifications",
            product_name=product_name,
            n_results=5
        )
        
        # Kombiniere alle Informationen
        product_info = "\n\n".join([
            f"Quelle: {doc['metadata'].get('title', 'Unbekannt')}\n{doc['content']}"
            for doc in retrieved_docs
        ])
        
        # 4. Hole gute Beispiele für Few-Shot Learning
        good_examples = feedback_system.get_good_examples(limit=3)
        
        # 5. Generiere strukturierte Produktbeschreibung
        result = webshop_generator.generate_product_description(
            product_name=product_name,
            product_info=product_info,
            style=request.style,
            good_examples=good_examples
        )
        
        # 6. Generiere SEO-Texte
        seo_data = webshop_generator.generate_seo_text(product_name, product_info)
        
        # 7. Automatische Qualitätsbewertung
        quality_eval = evaluate_text_quality(
            description=result.get('description', ''),
            technical_specs=result.get('technical_specs', {}),
            product_name=product_name
        )
        
        logger.info(f"Automatische Qualität: {quality_eval['overall_score']}/100 - Issues: {len(quality_eval['issues'])}")
        
        # 8. Speichere in Text-History
        import json
        text_entry = text_history.save_generated_text(
            product_name=product_name,
            generated_text=json.dumps(result, ensure_ascii=False),
            style=request.style,
            seo_data=seo_data
        )
        
        # DEBUG: Logge Response-Daten
        logger.info(f"🔍 Response description length: {len(result.get('description', ''))} Zeichen")
        logger.info(f"📦 Response keys: {list(result.keys())}")
        
        return WebshopResponse(
            description=result.get('description', ''),
            technical_specs=result.get('technical_specs', {}),
            seo_title=seo_data.get('meta_title', ''),
            seo_description=seo_data.get('meta_description', ''),
            seo_keywords=seo_data.get('keywords', ''),
            auto_quality_score=quality_eval['overall_score'],
            auto_evaluation=quality_eval
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Fehler bei Webshop-Text-Generierung: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/submit-feedback", response_model=FeedbackResponse)
async def submit_feedback(request: FeedbackRequest):
    """
    Speichert User-Feedback mit strukturierten Bewertungskriterien
    
    Rating: 1 (sehr schlecht) bis 5 (exzellent) - optional
    Oder strukturierte Scores für:
    - Grammatik (1-5)
    - Struktur (1-5)
    - FAB-Format (1-5)
    - Sprache (1-5)
    - Regelkonformität (1-5)
    """
    try:
        feedback_entry = feedback_system.save_feedback(
            product_name=request.product_name,
            generated_text=request.generated_text,
            rating=request.rating,
            user_comment=request.user_comment,
            improved_version=request.improved_version,
            # Strukturierte Bewertungen
            grammatik_score=request.grammatik_score,
            struktur_score=request.struktur_score,
            fab_format_score=request.fab_format_score,
            sprache_score=request.sprache_score,
            regelkonformitaet_score=request.regelkonformitaet_score,
            # Flags
            enthaelt_preise=request.enthaelt_preise,
            enthaelt_urls=request.enthaelt_urls,
            hat_nummerierungen=request.hat_nummerierungen,
            ist_fliesstext=request.ist_fliesstext,
            korrekte_satzanzahl=request.korrekte_satzanzahl
        )
        
        # Bei gutem Feedback (4-5 Sterne) wird es für Few-Shot Learning genutzt
        message = "Vielen Dank für Ihr detailliertes Feedback!"
        rating = request.rating or feedback_entry.get('rating')
        if rating and rating >= 4:
            message += " Ihre positive Bewertung hilft dem System besser zu werden."
        elif request.improved_version:
            message += " Ihre Verbesserung wird für zukünftige Texte berücksichtigt."
        
        return FeedbackResponse(
            message=message,
            feedback_id=feedback_entry['timestamp']
        )
        
    except Exception as e:
        logger.error(f"Fehler beim Speichern von Feedback: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/feedback-stats")
async def get_feedback_stats():
    """Gibt Feedback-Statistiken zurück"""
    try:
        return feedback_system.get_feedback_stats()
    except Exception as e:
        logger.error(f"Fehler beim Abrufen der Feedback-Stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/text-history", response_model=List[TextHistoryItem])
async def get_text_history(limit: int = 50):
    """
    Gibt die Historie aller generierten Texte zurück
    
    Args:
        limit: Maximale Anzahl (default: 50)
    """
    try:
        texts = text_history.get_all_texts(limit=limit)
        return texts
    except Exception as e:
        logger.error(f"Fehler beim Abrufen der Text-History: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/text-history/{text_id}")
async def get_text_by_id(text_id: str):
    """Holt einen spezifischen Text nach ID"""
    try:
        text = text_history.get_text_by_id(text_id)
        if not text:
            raise HTTPException(status_code=404, detail="Text nicht gefunden")
        return text
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Fehler beim Abrufen des Texts: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/rate-history-text")
async def rate_history_text(request: RateHistoryRequest):
    """
    Bewertet einen Text aus der History nachträglich
    """
    try:
        success = text_history.update_rating(
            text_id=request.text_id,
            rating=request.rating,
            comment=request.comment
        )
        
        if not success:
            raise HTTPException(status_code=404, detail="Text nicht gefunden")
        
        # Speichere auch im Feedback-System
        text = text_history.get_text_by_id(request.text_id)
        if text:
            feedback_system.save_feedback(
                product_name=text['product_name'],
                generated_text=text['generated_text'],
                rating=request.rating,
                user_comment=request.comment
            )
        
        return {"message": "Bewertung gespeichert", "text_id": request.text_id}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Fehler beim Bewerten: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/text-history-stats")
async def get_text_history_stats():
    """Gibt Statistiken über alle generierten Texte zurück"""
    try:
        return text_history.get_stats()
    except Exception as e:
        logger.error(f"Fehler beim Abrufen der History-Stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/text-history")
async def get_text_history(limit: int = 50):
    """Gibt alle generierten Texte zurück (für Bewertung)"""
    try:
        texts = text_history.get_all_texts(limit=limit)
        return {"texts": texts, "total": len(texts)}
    except Exception as e:
        logger.error(f"Fehler beim Abrufen der Text-History: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/text-history/{text_id}")
async def get_text_by_id(text_id: str):
    """Holt einen spezifischen Text anhand der ID"""
    try:
        text = text_history.get_text_by_id(text_id)
        if not text:
            raise HTTPException(status_code=404, detail="Text nicht gefunden")
        return text
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Fehler beim Abrufen des Textes: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Statische Dateien (Frontend HTML)
app.mount("/", StaticFiles(directory="../frontend", html=True), name="frontend")


if __name__ == "__main__":
    logger.info("Starte Produkt-Informations-Assistent API")
    uvicorn.run(app, host="0.0.0.0", port=8000)
