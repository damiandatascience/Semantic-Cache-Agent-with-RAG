"""
This package provides a complete agentic workflow implementation with semantic caching,
including intelligent query decomposition, research capabilities, quality evaluation,
and conditional routing.
"""

import time
import logging
from datetime import datetime
from typing import Dict, Any, Optional

from langgraph.graph import StateGraph, END

# Import state definitions
from app.agent.state import WorkflowState, initialize_metrics

# Import node functions
from app.agent.nodes import (
    initialize_nodes,
    decompose_query_node,
    check_cache_node,
    synthesize_response_node,
    evaluate_quality_node,
    research_node,
)

from app.agent.edges import (
    initialize_edges,
    route_after_cache_check,
    route_after_quality_evaluation,
)

from app.agent.tools import initialize_tools

# Configure logger
logger = logging.getLogger("agentic-workflow")


def initialize_agent(semantic_cache, knowledge_base_index, openai_embeddings):
    """
    Initialize all agent components with required dependencies.

    Args:
        semantic_cache: The semantic cache instance
        knowledge_base_index: Redis search index for the knowledge base
        openai_embeddings: OpenAI embeddings instance
    """
    initialize_nodes(semantic_cache)
    initialize_edges(semantic_cache)
    initialize_tools(knowledge_base_index, openai_embeddings)


def create_agent_graph():
    """
    Construct the LangGraph agent workflow.
    
    Returns:
        Compiled StateGraph application
    """
    workflow = StateGraph(WorkflowState)

    # Add nodes 
    workflow.add_node("decompose_query", decompose_query_node)
    workflow.add_node("check_cache", check_cache_node)
    workflow.add_node("research", research_node)
    workflow.add_node("evaluate_quality", evaluate_quality_node)
    workflow.add_node("synthesize", synthesize_response_node)

    # Set entry point to decomposition node
    workflow.set_entry_point("decompose_query")

    # Add edges
    workflow.add_edge("decompose_query", "check_cache")
    workflow.add_conditional_edges(
        "check_cache",
        route_after_cache_check,
        {
            "research": "research",  # Go to research if cache misses
            "synthesize": "synthesize",  # Skip to synthesis if all cached
        },
    )
    workflow.add_edge("research", "evaluate_quality")
    workflow.add_conditional_edges(
        "evaluate_quality",
        route_after_quality_evaluation,
        {
            "research": "research",
            "synthesize": "synthesize",
        },
    )
    workflow.add_edge("synthesize", END)

    return workflow.compile()


def run_agent(agent, query: str, enable_caching: bool = True) -> Dict[str, Any]:
    """Execute a query through the agentic workflow with comprehensive monitoring."""
    start_time = time.perf_counter()

    # Initialize state for the workflow
    initial_state: WorkflowState = {
        "original_query": query,
        "sub_questions": [],
        "sub_answers": {},
        "cache_hits": {},
        "cache_confidences": {},
        "cache_enabled": enable_caching,
        "research_iterations": {},
        "max_research_iterations": 2,
        "research_quality_scores": {},
        "research_feedback": {},
        "current_research_strategy": {},
        "final_response": None,
        "execution_path": [],
        "active_sub_question": None,
        "metrics": initialize_metrics(),
        "timestamp": datetime.now().isoformat(),
        "comparison_mode": False,
        "llm_calls": {},
        "trace_steps": [],
    }

    logger.info("=" * 80)

    try:
        # Execute the agentic workflow
        final_state = agent.invoke(initial_state)

        # Calculate total execution time and finalize metrics
        total_latency = (time.perf_counter() - start_time) * 1000
        
        # Update final metrics with total latency and execution path
        final_metrics = final_state["metrics"].copy()
        final_metrics["total_latency"] = total_latency
        final_metrics["execution_path"] = " → ".join(final_state["execution_path"])

        # Compile comprehensive results with cleaner structure
        result = {
            "original_query": query,
            "sub_questions": final_state["sub_questions"],
            "sub_answers": final_state["sub_answers"],
            "cache_hits": final_state["cache_hits"],
            "cache_confidences": final_state["cache_confidences"],
            "final_response": final_state["final_response"],
            "execution_path": final_metrics["execution_path"],
            "total_latency": f"{total_latency:.2f}ms",
            "metrics": final_metrics,
            "timestamp": final_state["timestamp"],
            "llm_calls": final_state.get("llm_calls", {}),
            "trace_steps": final_state.get("trace_steps", []),
        }

        logger.info("=" * 80)
        logger.info(f"✅ Workflow query completed in {total_latency:.2f}ms")

        return result

    except Exception as e:
        logger.error(f"❌ Workflow query failed: {e}")
        return {
            "original_query": query,
            "error": str(e),
            "timestamp": datetime.now().isoformat(),
        }


# ============================================================================
# LangGraph Studio Auto-Initialization
# ============================================================================
# This section initializes the agent for LangGraph Studio development.
# It is automatically executed when the CLI runs "langgraph dev"
# For production use via FastAPI, initialize_agent() should be called explicitly.

try:
    from app.core.config import settings
    from app.core.database import get_redis_client
    from app.services.cache_service import SemanticCacheWrapper
    from app.services.knowledge_base import KnowledgeBaseManager

    # Initialize services for Studio
    _redis_client = get_redis_client()
    _cache_service = SemanticCacheWrapper(
        name=settings.CACHE_NAME,
        distance_threshold=settings.CACHE_DISTANCE_THRESHOLD,
        ttl=settings.CACHE_TTL_SECONDS,
        redis_client=_redis_client
    )
    _kb_manager = KnowledgeBaseManager(_redis_client)

    # Note: For Studio, load KB via Gradio first, then use Studio for debugging
    # KB will be picked up from existing Redis data
    
    # Initialize agent (KB will be loaded when needed)
    # If no KB exists yet, Studio will show empty state
    initialize_agent(_cache_service, None, _kb_manager.embeddings)

    # Expose the graph for Studio
    agent_app = create_agent_graph()

    logger.info("✅ LangGraph Studio initialized successfully")

except Exception as e:
    logger.warning(f"⚠️ LangGraph Studio auto-initialization warning: {e}")
    logger.info("This is normal if you're running in production without LangGraph CLI")
    # Allow the module to load even if Studio init fails (production fallback)
    agent_app = None
