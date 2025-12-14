"""
Feedback-System für kontinuierliches Lernen
"""
import json
import os
from datetime import datetime
from typing import Dict, List, Optional
import logging
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class FeedbackSystem:
    """Verwaltet User-Feedback für kontinuierliche Modellverbesserung"""
    
    def __init__(self, feedback_dir: Path):
        self.feedback_dir = feedback_dir
        self.feedback_dir.mkdir(exist_ok=True)
        self.feedback_file = feedback_dir / "feedback_history.jsonl"
        self.good_examples_file = feedback_dir / "good_examples.jsonl"
        self.bad_examples_file = feedback_dir / "bad_examples.jsonl"
    
    def save_feedback(self, 
                     product_name: str,
                     generated_text: str,
                     rating: Optional[int] = None,
                     user_comment: Optional[str] = None,
                     improved_version: Optional[str] = None,
                     # Neue strukturierte Bewertungskriterien
                     grammatik_score: Optional[int] = None,
                     struktur_score: Optional[int] = None,
                     fab_format_score: Optional[int] = None,
                     sprache_score: Optional[int] = None,
                     regelkonformitaet_score: Optional[int] = None,
                     # Kategorische Flags
                     enthaelt_preise: Optional[bool] = None,
                     enthaelt_urls: Optional[bool] = None,
                     hat_nummerierungen: Optional[bool] = None,
                     ist_fliesstext: Optional[bool] = None,
                     korrekte_satzanzahl: Optional[bool] = None,
                     # Automatische Bewertung
                     auto_quality_score: Optional[float] = None,
                     auto_evaluation: Optional[Dict] = None) -> Dict:
        """
        Speichert User-Feedback mit strukturierten Bewertungskriterien
        
        Args:
            product_name: Produktname
            generated_text: Generierter Text
            rating: 1-5 Sterne (Legacy, optional)
            user_comment: Optionales Kommentar
            improved_version: Optionale verbesserte Version vom User
            
            Strukturierte Scores (je 1-5):
            grammatik_score: Grammatik und Rechtschreibung
            struktur_score: Textstruktur (2 Absätze, 4 Sätze)
            fab_format_score: FAB-Methode korrekt angewendet
            sprache_score: Deutsche Sprache, keine Anglizismen
            regelkonformitaet_score: Keine Preise, URLs, Vergleiche
            
            Kategorische Flags:
            enthaelt_preise: Text enthält Preise/Rabatte
            enthaelt_urls: Text enthält URLs/Shop-Namen
            hat_nummerierungen: Text hat Listen statt Fließtext
            ist_fliesstext: Text ist korrekter Fließtext
            korrekte_satzanzahl: 2 Absätze mit je 4 Sätzen
            
            Automatische Bewertung:
            auto_quality_score: Automatisch berechneter Score (0-100)
            auto_evaluation: Vollständiges Evaluationsergebnis
            
        Returns:
            Feedback-Eintrag
        """
        # Berechne Gesamt-Rating aus strukturierten Scores wenn vorhanden
        if all([grammatik_score, struktur_score, fab_format_score, sprache_score, regelkonformitaet_score]):
            calculated_rating = round(
                (grammatik_score + struktur_score + fab_format_score + 
                 sprache_score + regelkonformitaet_score) / 5
            )
            if rating is None:
                rating = calculated_rating
        
        feedback_entry = {
            'timestamp': datetime.now().isoformat(),
            'product_name': product_name,
            'generated_text': generated_text,
            'rating': rating,
            'user_comment': user_comment,
            'improved_version': improved_version,
            # Strukturierte Bewertungen
            'grammatik_score': grammatik_score,
            'struktur_score': struktur_score,
            'fab_format_score': fab_format_score,
            'sprache_score': sprache_score,
            'regelkonformitaet_score': regelkonformitaet_score,
            # Flags
            'enthaelt_preise': enthaelt_preise,
            'enthaelt_urls': enthaelt_urls,
            'hat_nummerierungen': hat_nummerierungen,
            'ist_fliesstext': ist_fliesstext,
            'korrekte_satzanzahl': korrekte_satzanzahl,
            # Automatische Bewertung
            'auto_quality_score': auto_quality_score,
            'auto_evaluation': auto_evaluation
        }
        
        # Speichere in Hauptdatei
        with open(self.feedback_file, 'a', encoding='utf-8') as f:
            f.write(json.dumps(feedback_entry, ensure_ascii=False) + '\n')
        
        # Speichere gute Beispiele separat (für Few-Shot Learning)
        if rating and rating >= 4:
            with open(self.good_examples_file, 'a', encoding='utf-8') as f:
                f.write(json.dumps(feedback_entry, ensure_ascii=False) + '\n')
        
        # Speichere schlechte Beispiele (zum Lernen was zu vermeiden ist)
        elif rating and rating <= 2:
            with open(self.bad_examples_file, 'a', encoding='utf-8') as f:
                f.write(json.dumps(feedback_entry, ensure_ascii=False) + '\n')
        
        logger.info(f"Feedback gespeichert: {product_name} - Rating: {rating}/5")
        return feedback_entry
    
    def get_good_examples(self, limit: int = 5) -> List[Dict]:
        """Holt die besten Beispiele für Few-Shot Learning"""
        examples = []
        
        if not self.good_examples_file.exists():
            return examples
        
        with open(self.good_examples_file, 'r', encoding='utf-8') as f:
            for line in f:
                examples.append(json.loads(line))
        
        # Sortiere nach Rating und Datum (neueste zuerst)
        examples.sort(key=lambda x: (x['rating'], x['timestamp']), reverse=True)
        return examples[:limit]
    
    def get_feedback_stats(self) -> Dict:
        """Gibt erweiterte Statistiken über das Feedback zurück"""
        if not self.feedback_file.exists():
            return {
                'total': 0, 
                'average_rating': 0, 
                'ratings': {},
                'average_scores': {},
                'common_issues': {}
            }
        
        ratings = []
        rating_counts = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
        
        # Strukturierte Scores sammeln
        grammatik_scores = []
        struktur_scores = []
        fab_format_scores = []
        sprache_scores = []
        regelkonformitaet_scores = []
        auto_quality_scores = []
        
        # Flags zählen
        issue_counts = {
            'enthaelt_preise': 0,
            'enthaelt_urls': 0,
            'hat_nummerierungen': 0,
            'nicht_fliesstext': 0,
            'falsche_satzanzahl': 0
        }
        
        total_entries = 0
        
        with open(self.feedback_file, 'r', encoding='utf-8') as f:
            for line in f:
                entry = json.loads(line)
                total_entries += 1
                
                # Legacy rating
                if entry.get('rating'):
                    rating = entry['rating']
                    ratings.append(rating)
                    rating_counts[rating] += 1
                
                # Strukturierte Scores
                if entry.get('grammatik_score'):
                    grammatik_scores.append(entry['grammatik_score'])
                if entry.get('struktur_score'):
                    struktur_scores.append(entry['struktur_score'])
                if entry.get('fab_format_score'):
                    fab_format_scores.append(entry['fab_format_score'])
                if entry.get('sprache_score'):
                    sprache_scores.append(entry['sprache_score'])
                if entry.get('regelkonformitaet_score'):
                    regelkonformitaet_scores.append(entry['regelkonformitaet_score'])
                if entry.get('auto_quality_score'):
                    auto_quality_scores.append(entry['auto_quality_score'])
                
                # Issue Flags
                if entry.get('enthaelt_preise'):
                    issue_counts['enthaelt_preise'] += 1
                if entry.get('enthaelt_urls'):
                    issue_counts['enthaelt_urls'] += 1
                if entry.get('hat_nummerierungen'):
                    issue_counts['hat_nummerierungen'] += 1
                if entry.get('ist_fliesstext') == False:
                    issue_counts['nicht_fliesstext'] += 1
                if entry.get('korrekte_satzanzahl') == False:
                    issue_counts['falsche_satzanzahl'] += 1
        
        avg_rating = sum(ratings) / len(ratings) if ratings else 0
        
        return {
            'total': total_entries,
            'average_rating': round(avg_rating, 2),
            'ratings': rating_counts,
            'improvement_trend': self._calculate_trend(ratings) if ratings else 'Keine Daten',
            'average_scores': {
                'grammatik': round(sum(grammatik_scores) / len(grammatik_scores), 2) if grammatik_scores else None,
                'struktur': round(sum(struktur_scores) / len(struktur_scores), 2) if struktur_scores else None,
                'fab_format': round(sum(fab_format_scores) / len(fab_format_scores), 2) if fab_format_scores else None,
                'sprache': round(sum(sprache_scores) / len(sprache_scores), 2) if sprache_scores else None,
                'regelkonformitaet': round(sum(regelkonformitaet_scores) / len(regelkonformitaet_scores), 2) if regelkonformitaet_scores else None,
                'auto_quality': round(sum(auto_quality_scores) / len(auto_quality_scores), 2) if auto_quality_scores else None
            },
            'common_issues': {
                'preise_prozent': round(issue_counts['enthaelt_preise'] / total_entries * 100, 1) if total_entries > 0 else 0,
                'urls_prozent': round(issue_counts['enthaelt_urls'] / total_entries * 100, 1) if total_entries > 0 else 0,
                'nummerierung_prozent': round(issue_counts['hat_nummerierungen'] / total_entries * 100, 1) if total_entries > 0 else 0,
                'kein_fliesstext_prozent': round(issue_counts['nicht_fliesstext'] / total_entries * 100, 1) if total_entries > 0 else 0,
                'falsche_struktur_prozent': round(issue_counts['falsche_satzanzahl'] / total_entries * 100, 1) if total_entries > 0 else 0
            },
            'issue_counts': issue_counts
        }
    
    def _calculate_trend(self, ratings: List[int]) -> str:
        """Berechnet ob sich die Ratings verbessern"""
        if len(ratings) < 10:
            return "Zu wenig Daten"
        
        # Vergleiche letzte 5 mit vorherigen 5
        recent = sum(ratings[-5:]) / 5
        previous = sum(ratings[-10:-5]) / 5
        
        if recent > previous + 0.3:
            return "Stark verbessert"
        elif recent > previous:
            return "Leicht verbessert"
        elif recent < previous - 0.3:
            return "Verschlechtert"
        else:
            return "Stabil"


# Singleton-Instanz
from config import DATA_DIR
feedback_system = FeedbackSystem(DATA_DIR / "feedback")
