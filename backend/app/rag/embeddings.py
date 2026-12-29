from __future__ import annotations

import logging
import threading
from collections import OrderedDict
from functools import lru_cache
from typing import Any
import numpy as np

from app.core.config import settings

logger = logging.getLogger(__name__)

_QUERY_CACHE_SIZE = 256

@lru_cache()
def _get_sentence_transformer_model(model_name: str) -> Any:
    try:
        from sentence_transformers import SentenceTransformer
        logger.info(f"Loading embedding model {model_name}")
        return SentenceTransformer(model_name)
    except (ImportError, Exception) as e:
        logger.warning(f"sentence-transformers not available ({e}). Using deterministic vectorizer fallback.")
        return None

class DeterministicFallbackEmbedder:
    """Lightweight deterministic feature embedder using sklearn HashingVectorizer.
    Produces fixed 384-dimensional normalized vectors when sentence-transformers is absent.
    """
    def __init__(self, n_features: int = 384):
        from sklearn.feature_extraction.text import HashingVectorizer
        self.vectorizer = HashingVectorizer(
            n_features=n_features,
            norm="l2",
            alternate_sign=False,
            token_pattern=r"(?u)\b\w+\b"
        )
        self.n_features = n_features

    def encode(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.empty((0, self.n_features))
        return self.vectorizer.transform(texts).toarray()

class EmbeddingService:
    def __init__(self):
        self.provider = getattr(settings, "EMBEDDING_PROVIDER", "local")
        self.model_name = getattr(settings, "EMBEDDING_MODEL", "all-MiniLM-L6-v2")
        self._fallback_embedder = None
        self._single_cache: OrderedDict[tuple[bool, str], list[float]] = OrderedDict()
        self._cache_lock = threading.Lock()
        
    def _get_model(self):
        return _get_sentence_transformer_model(self.model_name)

    def _get_fallback(self) -> DeterministicFallbackEmbedder:
        if self._fallback_embedder is None:
            self._fallback_embedder = DeterministicFallbackEmbedder(n_features=384)
        return self._fallback_embedder
        
    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
            
        if self.provider == "local":
            model = self._get_model()
            if model is not None:
                embeddings = model.encode(texts)
                return embeddings.tolist()
            # Seamless fallback to deterministic vectorizer
            fallback = self._get_fallback()
            return fallback.encode(texts).tolist()
        else:
            raise NotImplementedError(f"Provider {self.provider} not supported.")
            
    def embed_single(self, text: str) -> list[float]:
        key = (self.is_semantic, text)
        with self._cache_lock:
            cached = self._single_cache.get(key)
            if cached is not None:
                self._single_cache.move_to_end(key)
                return cached
        vector = self.embed([text])[0]
        with self._cache_lock:
            self._single_cache[key] = vector
            self._single_cache.move_to_end(key)
            while len(self._single_cache) > _QUERY_CACHE_SIZE:
                self._single_cache.popitem(last=False)
        return vector

    @property
    def is_semantic(self) -> bool:
        """True only when a real sentence model is loaded.

        The hashing fallback is a lexical bag of words, so it cannot contribute
        independent semantic signal to a hybrid ranking - only noise.
        """
        return self.provider == "local" and self._get_model() is not None
