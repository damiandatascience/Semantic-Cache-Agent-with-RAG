import time
import logging
from datetime import datetime
from typing import Optional
from langchain.schema import HumanMessage, SystemMessage

from app.agent.state import WorkflowState, initialize_metrics, update_metrics
from app.agent.llm_config import get_analysis_llm, get_research_llm
from app.agent.tools import search_knowledge_base
from app.services.cache_service import SemanticCacheWrapper

# Import new logic modules
from app.agent.logic import decomposition
from app.agent.logic import cache as cache_logic
from app.agent.logic import research as research_logic
from app.agent.logic import synthesis
from app.agent.logic import quality


# Configure logger
logger = logging.getLogger("agentic-workflow")

# Global cache variable that will be set by the workflow initialization
cache: Optional[SemanticCacheWrapper] = None

def initialize_nodes(semantic_cache: SemanticCacheWrapper):
    """
    Initialize the nodes with required dependencies.

    Args:
        semantic_cache: The semantic cache instance
    """
    global cache
    cache = semantic_cache

# ==========================================
# 1. DECOMPOSE QUERY NODE
# ==========================================

def decompose_query_node(state: WorkflowState) -> WorkflowState:
    """
    Decompose complex queries into focused, cacheable sub-questions.
    Delegates to decomposition logic.
    """
    start_time = time.perf_counter()
    query = state["original_query"]
    logger.info(f"🧠 Decomposing query...: '{query[:50]}...'")

    try:
        # 1. Construir Prompt para enviar al LLM.
        prompt = decomposition.build_decomposition_prompt(query)

        # 2. Invocar al LLM: obtener instancia → envolver prompt → invocar → recibir response
        response = get_analysis_llm().invoke([HumanMessage(content=prompt)])
        
        # Tracking de uso de LLM
        llm_calls = state.get("llm_calls", {}).copy()
        llm_calls["analysis_llm"] = llm_calls.get("analysis_llm", 0) + 1

        # 3. Procesa y limpia la respuesta del LLM para extraer una lista de sub-preguntas válidas.
        sub_questions = decomposition.parse_decomposition_response(response.content, query)
        
        # Logging del resultado
        decomposition_time = (time.perf_counter() - start_time) * 1000
        if len(sub_questions) == 1:
            logger.info(f"🧠 Kept as single question in {decomposition_time:.2f}ms")
        else:
            logger.info(f"🧠 Decomposed into {len(sub_questions)} sub-questions in {decomposition_time:.2f}ms")

        # 4. Inicializar Estado de Investigación
        research_state = decomposition.initialize_research_state(sub_questions)

        # 5. Actualizar Métricas
        updated_metrics = update_metrics(
            state.get("metrics", initialize_metrics()),
            decomposition_latency=decomposition_time,
            sub_question_count=len(sub_questions),
            llm_calls={"analysis_llm": llm_calls.get("analysis_llm", 0)}
        )

        # 6. Construir Estado Final
        logger.info("🧠 Query decomposition complete")
        return {
            **state,
            "sub_questions": sub_questions,
            "sub_answers": {},
            "cache_hits": {},
            "cache_confidences": {},
            **research_state,
            "execution_path": state.get("execution_path", []) + ["decomposed"],
            "llm_calls": llm_calls,
            "metrics": updated_metrics,
        }

    except Exception as e:
        return _create_fallback_state(state, e)

def _create_fallback_state(state: WorkflowState, error: Exception) -> WorkflowState:
    query = state["original_query"]
    logger.error(f"❌ Decomposition failed: {error}")
    
    research_state = decomposition.initialize_research_state([query])
    
    return {
        **state,
        "sub_questions": [query],
        "sub_answers": {},
        "cache_hits": {},
        "cache_confidences": {},
        **research_state,
        "execution_path": state.get("execution_path", []) + ["decomposition_failed"],
    }

# ==========================================
# 2. CHECK CACHE NODE
# ==========================================

def check_cache_node(state: WorkflowState) -> WorkflowState:
    """
    Check semantic cache for each sub-question independently.
    Delegates to cache logic.
    """
    if not cache:
        raise RuntimeError(
            "Cache not initialized. Please call initialize_nodes() first."
        )

    start_time = time.perf_counter()
    sub_questions = state.get("sub_questions", [])
    logger.info(f"🔍 Supervisor: Checking cache for {len(sub_questions)} sub-questions")

    try:
        # 1. Handle Cache Disabled (A/B Testing)
        if not state.get("cache_enabled", True):
            return cache_logic.handle_cache_disabled(state, sub_questions)

        # 2. Perform Cache Checks
        cache_hits, cache_confidences, sub_answers, total_hits = cache_logic.perform_cache_checks(sub_questions, cache)

        # 3. Calculate Metrics
        cache_latency = (time.perf_counter() - start_time) * 1000
        hit_rate = total_hits / len(sub_questions) if sub_questions else 0

        logger.info(
            f"🔍 Cache check complete: {total_hits}/{len(sub_questions)} hits ({hit_rate:.1%}) in {cache_latency:.2f}ms"
        )

        updated_metrics = update_metrics(
            state.get("metrics", initialize_metrics()),
            cache_latency=cache_latency,
            cache_hit_rate=hit_rate,
            cache_hits_count=total_hits
        )

        # 4. Return Updated State
        return {
            **state,
            "cache_hits": cache_hits,
            "cache_confidences": cache_confidences,
            "sub_answers": {**state.get("sub_answers", {}), **sub_answers},
            "execution_path": state.get("execution_path", []) + ["cache_checked"],
            "metrics": updated_metrics,
            "trace_steps": state.get("trace_steps", []) + [{
                "step": "Cache Check",
                "details": f"Checked {len(sub_questions)} questions. Hits: {total_hits}/{len(sub_questions)}",
                "timestamp": datetime.now().isoformat()
            }]
        }

    except Exception as e:
        return _create_cache_fallback_state(state, sub_questions, e)

def _create_cache_fallback_state(state: WorkflowState, sub_questions: list, error: Exception) -> WorkflowState:
    logger.error(f"❌ Cache check failed: {error}")
    return {
        **state,
        "cache_hits": {sq: False for sq in sub_questions},
        "cache_confidences": {sq: 0.0 for sq in sub_questions},
        "execution_path": state.get("execution_path", []) + ["cache_error"],
    }

# ==========================================
# 3. SYNTHESIZE RESPONSE NODE
# ==========================================

def synthesize_response_node(state: WorkflowState) -> WorkflowState:
    """
    Synthesize sub-answers into a coherent, comprehensive response.
    Delegates to synthesis logic.
    """
    start_time = time.perf_counter()
    sub_questions = state.get("sub_questions", [])
    sub_answers = state.get("sub_answers", {})

    logger.info(f"🔗 Supervisor: Synthesizing {len(sub_answers)} answers into final response")

    try:
        # 1. Format Context
        qa_pairs_text = synthesis.format_qa_pairs(sub_questions, sub_answers)
        
        if not qa_pairs_text:
            logger.warning("⚠️ No answers available for synthesis")
            return _create_synthesis_fallback(state, "no_answers")

        # 2. Build Prompt
        prompt = synthesis.build_synthesis_prompt(state['original_query'], qa_pairs_text)

        # 3. Call LLM
        messages = [
            SystemMessage(content="You are a helpful customer support assistant."),
            HumanMessage(content=prompt),
        ]
        response = get_analysis_llm().invoke(messages)
        final_response = response.content.strip()

        # 4. Update Metrics & State
        synthesis_time = (time.perf_counter() - start_time) * 1000
        llm_calls = state.get("llm_calls", {}).copy()
        llm_calls["analysis_llm"] = llm_calls.get("analysis_llm", 0) + 1

        logger.info(f"🔗 Response synthesized in {synthesis_time:.2f}ms")
        logger.info(f"📝 Final response: {final_response[:100]}...")

        updated_metrics = update_metrics(
            state.get("metrics", initialize_metrics()),
            synthesis_latency=synthesis_time,
            llm_calls={"analysis_llm": llm_calls.get("analysis_llm", 0)}
        )

        return {
            **state,
            "final_response": final_response,
            "execution_path": state.get("execution_path", []) + ["synthesized"],
            "llm_calls": llm_calls,
            "metrics": updated_metrics,
        }

    except Exception as e:
        logger.error(f"❌ Response synthesis failed: {e}")
        return _create_synthesis_fallback(state, "error")

def _create_synthesis_fallback(state: WorkflowState, reason: str) -> WorkflowState:
    if reason == "no_answers":
        msg = "I apologize, but I couldn't find answers to your question. Please try rephrasing or contact support directly."
        path = "synthesis_failed"
    else:
        msg = "I apologize, but I encountered an error while preparing your response. Please try again or contact support."
        path = "synthesis_error"
        
    return {
        **state,
        "final_response": msg,
        "execution_path": state.get("execution_path", []) + [path],
    }

# ==========================================
# 4. EVALUATE QUALITY NODE
# ==========================================

def evaluate_quality_node(state: WorkflowState) -> WorkflowState:
    """
    Evaluate the quality and adequacy of research results before synthesis.
    Delegates to quality logic.
    """
    start_time = time.perf_counter()
    sub_questions = state.get("sub_questions", [])
    sub_answers = state.get("sub_answers", {})
    cache_hits = state.get("cache_hits", {})
    
    logger.info(f"🎯 Quality Evaluation: Evaluating research quality for {len(sub_answers)} answers")

    quality_scores = state.get("research_quality_scores", {}).copy()
    feedback = state.get("research_feedback", {}).copy()
    
    # Track LLM usage
    llm_calls = state.get("llm_calls", {}).copy()
    research_llm_calls = 0

    try:
        for sub_question in sub_questions:
            # 1. Check if evaluation is needed
            if not quality.should_evaluate(sub_question, sub_answers, cache_hits):
                if cache_hits.get(sub_question):
                    quality_scores[sub_question] = 1.0
                continue

            # 2. Evaluate single answer
            answer = sub_answers[sub_question]
            iteration = state.get("research_iterations", {}).get(sub_question, 0)
            
            score, feedback_text = quality.evaluate_single_answer(sub_question, answer, iteration)
            research_llm_calls += 1
            
            # 3. Update scores
            quality_scores[sub_question] = score
            feedback[sub_question] = feedback_text
            
            quality.log_evaluation_result(sub_question, score)

        # 4. Update Metrics & State
        evaluation_time = (time.perf_counter() - start_time) * 1000
        llm_calls["research_llm"] = llm_calls.get("research_llm", 0) + research_llm_calls

        logger.info(f"🎯 Quality evaluation complete in {evaluation_time:.2f}ms")

        updated_metrics = update_metrics(
            state.get("metrics", initialize_metrics()),
            llm_calls={"research_llm": llm_calls.get("research_llm", 0)}
        )

        return {
            **state,
            "research_quality_scores": quality_scores,
            "research_feedback": feedback,
            "execution_path": state.get("execution_path", []) + ["quality_evaluated"],
            "metrics": updated_metrics,
            "llm_calls": llm_calls
        }

    except Exception as e:
        logger.error(f"❌ Quality evaluation failed: {e}")
        return {
            **state,
            "execution_path": state.get("execution_path", []) + ["quality_evaluation_failed"],
        }

# ==========================================
# 5. RESEARCH NODE
# ==========================================
def research_node(state: WorkflowState) -> WorkflowState:
    """
    Executes the research phase for sub-questions requiring external information.
    Delegates to research logic.
    """
    start_time = time.perf_counter()
    
    cache_hits = state.get("cache_hits", {})
    sub_answers = state.get("sub_answers", {}).copy()
    research_iterations = state.get("research_iterations", {}).copy()
    current_strategies = state.get("current_research_strategy", {}).copy()
    feedback = state.get("research_feedback", {})
    
    # Track LLM usage
    llm_calls = state.get("llm_calls", {}).copy()

    logger.info("🔬 Research: Starting investigation with strategy adaptation")

    try:
        # DELEGACIÓN: Llamar a la nueva lógica
        updated_answers, updated_iterations, updated_strategies, questions_researched, new_llm_calls = \
            research_logic.perform_research(
                cache_hits, 
                sub_answers, 
                research_iterations, 
                current_strategies, 
                feedback
            )

        # Actualizar métricas
        research_time = (time.perf_counter() - start_time) * 1000
        llm_calls["research_llm"] = llm_calls.get("research_llm", 0) + new_llm_calls

        logger.info(f"🔬 Research complete: {questions_researched} questions researched in {research_time:.2f}ms")

        updated_metrics = update_metrics(
            state.get("metrics", initialize_metrics()),
            research_latency=research_time,
            questions_researched=questions_researched,
            total_research_iterations=sum(updated_iterations.values()),
            llm_calls={"research_llm": llm_calls.get("research_llm", 0)}
        )

        return {
            **state,
            "sub_answers": updated_answers,
            "research_iterations": updated_iterations,
            "current_research_strategy": updated_strategies,
            "execution_path": state.get("execution_path", []) + ["researched"],
            "llm_calls": llm_calls,
            "metrics": updated_metrics,
        }

    except Exception as e:
        logger.error(f"❌ Research failed: {e}")
        
        # LÓGICA DE FALLBACK ORIGINAL RESTAURADA
        # Provide fallback answers for failed research
        for sub_question, is_cached in cache_hits.items():
            if not is_cached and sub_question not in sub_answers:
                sub_answers[sub_question] = (
                    "I encountered an error while researching this question. Please contact support for assistance."
                )

        return {
            **state,
            "sub_answers": sub_answers,
            "execution_path": state.get("execution_path", []) + ["research_failed"],
            "llm_calls": llm_calls,
        }
