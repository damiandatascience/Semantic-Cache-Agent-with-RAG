"""
Semantic Cache Wrapper
"""

from typing import List, Optional

import logging
import redis
from pydantic import BaseModel
from redisvl.extensions.cache.embeddings import EmbeddingsCache
from redisvl.extensions.cache.llm import SemanticCache
from redisvl.utils.vectorize import HFTextVectorizer


from app.core.config import settings

logger = logging.getLogger(__name__)

class CacheResult(BaseModel):
    """
    Standardized result for cache wrapper outputs.

    Core Fields:
    - prompt: cache key text
    - response: cached response text
    - vector_distance: semantic distance from vector index (lower = more similar)
    - cosine_similarity: cosine similarity score (higher = more similar)

    """

    # Core fields
    prompt: str
    response: str
    vector_distance: float
    cosine_similarity: float


class CacheResults(BaseModel):
    query: str
    matches: List[CacheResult]

    def __repr__(self):
        return f"(Query: '{self.query}', Matches: {[m.prompt for m in self.matches]})"


class SemanticCacheWrapper:
    def __init__(
        self,
        redis_client: redis.Redis,
        name: str = "semantic-cache",
        distance_threshold: float = 0.3,
        ttl: int = 3600,
    ):
        # Asignamos el cliente directamente
        self.redis = redis_client
      
        # Store the embeddings of the questions in Reddis.
        self.embeddings_cache = EmbeddingsCache(redis_client=self.redis, ttl=ttl * 24)
        
        # configure the embedding model and attach a cache to store computed vectors for performance.
        self.langcache_embed = HFTextVectorizer(
            model="redis/langcache-embed-v1", cache=self.embeddings_cache
        )
        self.cache = SemanticCache(
            name=name,
            vectorizer=self.langcache_embed,
            redis_client=self.redis,
            distance_threshold=distance_threshold,
            ttl=ttl,
        )

    # -------------------
    # Cache check methods
    # -------------------
    def check(
        self,
        query: str,
        distance_threshold: Optional[float] = None,
        num_results: int = 1,
    ) -> List[CacheResult]:
        """
        Check semantic cache for a single query.

        Args:
            query: The query string to search for
            distance_threshold: Maximum semantic distance (lower = more similar)
            num_results: Maximum number of results to return

        Returns:
            List of CacheResult objects (empty list if no matches)
        """

        # Get candidates from semantic cache
        candidates = self.cache.check(
            query, distance_threshold=distance_threshold, num_results=num_results
        )

        # Exit early if nothing to show
        if not candidates:
            return CacheResults(query=query, matches=[])

        results: List[CacheResult] = []
        # Convert to CacheResult objects and apply final filtering
        for item in candidates[:num_results]:
            # Create cache result with metadata
            result = dict(item)
            result["vector_distance"] = float(result.get("vector_distance", 0.0))
            result["cosine_similarity"] = float((2 - result["vector_distance"]) / 2)
            result["query"] = query

            results.append(CacheResult(**result))

        return CacheResults(query=query, matches=results)


