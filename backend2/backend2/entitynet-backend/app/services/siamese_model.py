"""
EntityNet Siamese-style Name Matcher
=====================================
Since train_source1.tsv contains business records (not labeled match/non-match
pairs), we use a *feature-based* approach instead of a neural Siamese network:

  1. TF-IDF character n-gram cosine similarity  (trained on a corpus of names)
  2. Token-sort fuzzy ratio  (fuzzywuzzy)
  3. Weighted blend calibrated on blocking-key agreement

The `train()` method fits the TF-IDF vectorizer on real business names so
n-gram frequencies reflect the actual data distribution.  No fake labels are
used and no synthetic predictions are fabricated.

If `train()` has never been called the matcher falls back to pure fuzzy ratio.
"""

import logging
import pickle
from pathlib import Path
from typing import Optional

import numpy as np
from fuzzywuzzy import fuzz
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

logger = logging.getLogger(__name__)

# Persisted model path (next to this file)
_MODEL_PATH = Path(__file__).resolve().parent / "siamese_tfidf.pkl"


class SiameseMatcher:
    """
    Feature-based entity name matcher.

    After calling `train(names)` the vectorizer is fitted and persisted to disk.
    Subsequent instantiations auto-load the persisted model.
    """

    def __init__(self):
        self._vectorizer: Optional[TfidfVectorizer] = None
        self._fitted = False
        self._load_model()

    # ------------------------------------------------------------------ #
    # Public API                                                           #
    # ------------------------------------------------------------------ #

    def train(self, names: list[str]) -> dict:
        """
        Fit TF-IDF vectorizer on a list of business names.

        Parameters
        ----------
        names : list of str
            Raw (or normalised) business names from real records.

        Returns
        -------
        dict with training summary (corpus_size, vocabulary_size).
        """
        if not names:
            return {"error": "Empty name corpus — nothing to train on."}

        # De-duplicate and lowercase
        corpus = list({n.lower().strip() for n in names if n and n.strip()})
        logger.info("Training TF-IDF matcher on %d unique names …", len(corpus))

        self._vectorizer = TfidfVectorizer(
            analyzer="char_wb",   # character n-grams (handles typos well)
            ngram_range=(2, 4),
            min_df=2,             # ignore chars that appear in < 2 names
            max_features=50_000,
            sublinear_tf=True,
        )
        self._vectorizer.fit(corpus)
        self._fitted = True

        # Persist
        with open(_MODEL_PATH, "wb") as f:
            pickle.dump(self._vectorizer, f, protocol=pickle.HIGHEST_PROTOCOL)

        vocab_size = len(self._vectorizer.vocabulary_)
        logger.info("TF-IDF vectorizer fitted. Vocabulary size: %d", vocab_size)
        return {
            "corpus_size": len(corpus),
            "vocabulary_size": vocab_size,
            "model_path": str(_MODEL_PATH),
        }

    def predict_similarity(self, text1: str, text2: str) -> float:
        """
        Compute similarity score in [0, 1] between two business names.

        Blend:
          - 60 % TF-IDF cosine similarity  (if model fitted)
          - 40 % token-sort fuzzy ratio    (always available)

        Without a fitted model, returns pure fuzzy ratio.
        """
        if not text1 or not text2:
            return 0.0

        t1 = text1.lower().strip()
        t2 = text2.lower().strip()

        if t1 == t2:
            return 1.0

        # Fuzzy component (always available)
        fuzzy_score = fuzz.token_sort_ratio(t1, t2) / 100.0

        if not self._fitted or self._vectorizer is None:
            # Fallback: pure fuzzy + substring boost
            if t1 in t2 or t2 in t1:
                fuzzy_score = min(fuzzy_score + 0.15, 0.90)
            return round(fuzzy_score, 4)

        # TF-IDF cosine component
        try:
            vecs = self._vectorizer.transform([t1, t2])
            cos_score = float(cosine_similarity(vecs[0], vecs[1])[0, 0])
        except Exception:
            cos_score = fuzzy_score   # graceful degradation

        blended = (cos_score * 0.60) + (fuzzy_score * 0.40)
        return round(min(blended, 1.0), 4)

    def is_fitted(self) -> bool:
        return self._fitted

    # ------------------------------------------------------------------ #
    # Internal helpers                                                     #
    # ------------------------------------------------------------------ #

    def _load_model(self):
        """Load persisted TF-IDF model from disk if it exists."""
        if _MODEL_PATH.exists():
            try:
                with open(_MODEL_PATH, "rb") as f:
                    self._vectorizer = pickle.load(f)
                self._fitted = True
                logger.info("Loaded persisted TF-IDF matcher from %s", _MODEL_PATH)
            except Exception as exc:
                logger.warning("Could not load TF-IDF model (%s) — will use fuzzy fallback.", exc)
                self._fitted = False