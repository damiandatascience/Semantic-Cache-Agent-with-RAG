import logging
from typing import List, Dict, Any, Tuple
from app.agent.state import WorkflowState, initialize_metrics, update_metrics
from app.services.cache_service import SemanticCacheWrapper

logger = logging.getLogger("agentic-workflow")

def handle_cache_disabled(state: WorkflowState, sub_questions: List[str]) -> WorkflowState:
    logger.info("🔀 Cache disabled - treating all as cache misses for comparison")
    
    updated_metrics = update_metrics(
        state.get("metrics", initialize_metrics()),
        cache_latency=0.0,
        cache_hit_rate=0.0,
        cache_hits_count=0
    )
    
    return {
        **state,
        "cache_hits": {sq: False for sq in sub_questions},
        "cache_confidences": {sq: 0.0 for sq in sub_questions},
        "execution_path": state.get("execution_path", []) + ["cache_disabled"],
        "metrics": updated_metrics,
    }

def calculate_confidence(vector_distance: float) -> float:
    return (2.0 - vector_distance) / 2.0

def perform_cache_checks(sub_questions: List[str], cache: SemanticCacheWrapper) -> Tuple[Dict[str, bool], Dict[str, float], Dict[str, str], int]:
    cache_hits = {}
    cache_confidences = {}
    sub_answers = {}
    total_hits = 0

    for sub_question in sub_questions:
        cache_results = cache.check(sub_question, num_results=1)

        if cache_results.matches:
            result = cache_results.matches[0]
            confidence = calculate_confidence(result.vector_distance)
            
            cache_hits[sub_question] = True
            cache_confidences[sub_question] = confidence
            sub_answers[sub_question] = result.response
            total_hits += 1

            logger.info(f"   ✅ Cache HIT: '{sub_question[:40]}...' (confidence: {confidence:.3f})")
        else:
            cache_hits[sub_question] = False
            cache_confidences[sub_question] = 0.0
            logger.info(f"   ❌ Cache MISS: '{sub_question[:40]}...'")
            
    return cache_hits, cache_confidences, sub_answers, total_hits
