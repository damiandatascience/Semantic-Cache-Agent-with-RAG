"""
This module centralizes all LLM model configurations and provides
singleton instances for consistent model usage across the workflow.
"""

import logging
from typing import Optional

from langchain_openai import ChatOpenAI
from app.core.config import settings

# Configure logger
logger = logging.getLogger("agentic-workflow")

# Global LLM instances (singletons)
_analysis_llm: Optional[ChatOpenAI] = None
_research_llm: Optional[ChatOpenAI] = None


def get_analysis_llm() -> ChatOpenAI:
    """
    Obtiene (o crea) la instancia del LLM.
    
    Responsabilidades:
    1. Crear la instancia del LLM (solo la primera vez que se llama)
    2. Retornar la instancia (siempre)
    
    Patrón Singleton: Reutiliza la misma instancia en todas las llamadas
    para eficiencia y consistencia.
    
    Usos del LLM:
    - Descomposición de queries (decompose_query_node)
    - Síntesis de respuestas (synthesize_response_node)
    - Tareas de razonamiento de alto nivel
    
    Returns:
        ChatOpenAI: Instancia configurada del LLM
    """
    global _analysis_llm
    if _analysis_llm is None:
        _analysis_llm = ChatOpenAI(
            model=settings.ANALYSIS_MODEL, 
            temperature=0.1, 
            max_tokens=400,
            api_key=settings.OPENAI_API_KEY
        )
        logger.debug("Initialized analysis LLM: %s", settings.ANALYSIS_MODEL)
    return _analysis_llm


def get_research_llm() -> ChatOpenAI:
    """
    Get the configured research LLM instance.
    
    This LLM is used for:
    - Research tasks via ReAct agent
    - Quality evaluation
    - Knowledge base searches
    
    Returns:
        ChatOpenAI: Configured GPT-4o-mini instance for research
    """
    global _research_llm
    if _research_llm is None:
        _research_llm = ChatOpenAI(
            model=settings.RESEARCH_MODEL, 
            temperature=0.2, 
            max_tokens=400,
            api_key=settings.OPENAI_API_KEY
        )
        logger.debug("Initialized research LLM: %s", settings.RESEARCH_MODEL)
    return _research_llm