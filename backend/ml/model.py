"""
Infralink ML Model Scoring Service.
Blends character n-gram TF-IDF cosine similarity with token-sort fuzzy ratio.
"""

import logging
import pickle
from pathlib import Path
from typing import Optional, Tuple
from fuzzywuzzy import fuzz
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

logger = logging.getLogger(__name__)

# Search candidates for the trained model artifact
_CURRENT_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _CURRENT_DIR.parent.parent
_MODEL_CANDIDATES = [
    _CURRENT_DIR / "siamese_tfidf.pkl",
    _REPO_ROOT / "backend2" / "backend2" / "entitynet-backend" / "app" / "services" / "siamese_tfidf.pkl",
    _REPO_ROOT / "data" / "siamese_tfidf.pkl",
]


class BusinessNameMatcher:
    """
    Production-grade business name similarity matcher.
    Combines:
    1. TF-IDF character (2-4)-gram cosine similarity (trained on real business corpus)
    2. Token-sort fuzzy matching (handles word reorderings e.g. 'Sharma Traders' vs 'Traders Sharma')
    3. Exact and substring bonuses
    """

    def __init__(self):
        self._vectorizer: Optional[TfidfVectorizer] = None
        self._fitted = False
        self._load_model()

    def _load_model(self):
        for path in _MODEL_CANDIDATES:
            if path.is_file():
                try:
                    with open(path, "rb") as f:
                        self._vectorizer = pickle.load(f)
                    self._fitted = True
                    logger.info("Successfully loaded TF-IDF matcher from %s", path)
                    return
                except Exception as exc:
                    logger.warning("Failed to load model from %s: %s", path, exc)
        logger.info("No persisted TF-IDF model found; operating in robust fuzzy-fallback mode.")

    def is_fitted(self) -> bool:
        return self._fitted

    def predict_similarity(self, name1: str, name2: str) -> float:
        """
        Computes composite similarity score in [0.0, 1.0].
        """
        if not name1 or not name2:
            return 0.0

        t1 = name1.lower().strip()
        t2 = name2.lower().strip()

        if t1 == t2:
            return 1.0

        fuzzy_score = fuzz.token_sort_ratio(t1, t2) / 100.0

        # Substring exact check (e.g. 'Infosys' inside 'Infosys Technologies')
        if (t1 in t2 or t2 in t1) and min(len(t1), len(t2)) >= 5:
            fuzzy_score = max(fuzzy_score, 0.85)

        if not self._fitted or self._vectorizer is None:
            return round(min(fuzzy_score, 1.0), 4)

        try:
            vecs = self._vectorizer.transform([t1, t2])
            cos_score = float(cosine_similarity(vecs[0], vecs[1])[0, 0])
        except Exception:
            cos_score = fuzzy_score

        # Blended score: 60% TF-IDF n-grams + 40% Token Sort Fuzzy
        blended = (cos_score * 0.60) + (fuzzy_score * 0.40)
        return round(min(blended, 1.0), 4)


# Global singleton instance
matcher_service = BusinessNameMatcher()
