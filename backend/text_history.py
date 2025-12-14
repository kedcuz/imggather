"""
Text-History Manager für generierte Produkttexte
"""
import json
from datetime import datetime
from typing import List, Dict, Optional
from pathlib import Path
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TextHistory:
    """Verwaltet die Historie aller generierten Texte"""
    
    def __init__(self, history_dir: Path):
        self.history_dir = history_dir
        self.history_dir.mkdir(exist_ok=True)
        self.history_file = history_dir / "generated_texts.jsonl"
    
    def save_generated_text(self, 
                          product_name: str,
                          generated_text: str,
                          style: str,
                          seo_data: Dict) -> Dict:
        """
        Speichert einen generierten Text
        
        Returns:
            Text-Eintrag mit ID
        """
        text_entry = {
            'id': datetime.now().strftime('%Y%m%d_%H%M%S_%f'),
            'timestamp': datetime.now().isoformat(),
            'product_name': product_name,
            'generated_text': generated_text,
            'style': style,
            'seo_title': seo_data.get('meta_title', ''),
            'seo_description': seo_data.get('meta_description', ''),
            'seo_keywords': seo_data.get('keywords', ''),
            'rating': None,
            'user_comment': None
        }
        
        with open(self.history_file, 'a', encoding='utf-8') as f:
            f.write(json.dumps(text_entry, ensure_ascii=False) + '\n')
        
        logger.info(f"Text gespeichert: {product_name} (ID: {text_entry['id']})")
        return text_entry
    
    def get_all_texts(self, limit: Optional[int] = None) -> List[Dict]:
        """Holt alle generierten Texte (neueste zuerst)"""
        if not self.history_file.exists():
            return []
        
        texts = []
        with open(self.history_file, 'r', encoding='utf-8') as f:
            for line in f:
                texts.append(json.loads(line))
        
        # Sortiere nach Datum (neueste zuerst)
        texts.sort(key=lambda x: x['timestamp'], reverse=True)
        
        if limit:
            return texts[:limit]
        return texts
    
    def get_text_by_id(self, text_id: str) -> Optional[Dict]:
        """Holt einen spezifischen Text nach ID"""
        if not self.history_file.exists():
            return None
        
        with open(self.history_file, 'r', encoding='utf-8') as f:
            for line in f:
                entry = json.loads(line)
                if entry['id'] == text_id:
                    return entry
        return None
    
    def update_rating(self, text_id: str, rating: int, comment: Optional[str] = None) -> bool:
        """
        Aktualisiert die Bewertung eines Texts
        
        Returns:
            True wenn erfolgreich
        """
        if not self.history_file.exists():
            return False
        
        # Lese alle Einträge
        entries = []
        updated = False
        
        with open(self.history_file, 'r', encoding='utf-8') as f:
            for line in f:
                entry = json.loads(line)
                if entry['id'] == text_id:
                    entry['rating'] = rating
                    entry['user_comment'] = comment
                    entry['rated_at'] = datetime.now().isoformat()
                    updated = True
                entries.append(entry)
        
        if updated:
            # Schreibe alle Einträge zurück
            with open(self.history_file, 'w', encoding='utf-8') as f:
                for entry in entries:
                    f.write(json.dumps(entry, ensure_ascii=False) + '\n')
            logger.info(f"Bewertung aktualisiert für ID {text_id}: {rating} Sterne")
        
        return updated
    
    def get_stats(self) -> Dict:
        """Gibt Statistiken über alle Texte zurück"""
        texts = self.get_all_texts()
        
        if not texts:
            return {
                'total_generated': 0,
                'total_rated': 0,
                'average_rating': 0,
                'by_style': {}
            }
        
        rated_texts = [t for t in texts if t.get('rating') is not None]
        
        # Statistiken pro Stil
        by_style = {}
        for text in texts:
            style = text['style']
            if style not in by_style:
                by_style[style] = {'count': 0, 'rated': 0, 'avg_rating': 0}
            by_style[style]['count'] += 1
            if text.get('rating'):
                by_style[style]['rated'] += 1
        
        avg_rating = 0
        if rated_texts:
            avg_rating = sum(t['rating'] for t in rated_texts) / len(rated_texts)
        
        return {
            'total_generated': len(texts),
            'total_rated': len(rated_texts),
            'average_rating': round(avg_rating, 2),
            'by_style': by_style
        }


# Singleton-Instanz
from config import DATA_DIR
text_history = TextHistory(DATA_DIR / "history")
