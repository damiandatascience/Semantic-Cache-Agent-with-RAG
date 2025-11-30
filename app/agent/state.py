"""
This module contains the TypedDict definitions that define the structure
of data flowing through the LangGraph workflow.
"""

from typing import List, Dict, Any, Optional, TypedDict


class WorkflowMetrics(TypedDict):
    """
    Consolidated metrics for workflow performance tracking.
    
    Groups related metrics for cleaner organization and easier analysis.
    """
    # --- 1. Tiempos (Performance Timing) ---
    # Aquí medimos la velocidad. Todo está en milisegundos (ms).
    total_latency: float         # Tiempo total (lo que siente el usuario).
    decomposition_latency: float # Tiempo "pensando" y dividiendo.
    cache_latency: float         # Tiempo buscando en Redis (debe ser bajísimo).
    research_latency: float      # Tiempo investigando fuera (lo lento).
    synthesis_latency: float     # Tiempo redactando la respuesta final.
    
    # --- 2. Efectividad del Caché (Cache Effectiveness) ---
    # Aquí medimos si tu sistema está ahorrando trabajo.
    cache_hit_rate: float  # Porcentaje de éxito (0.0 a 1.0).
    cache_hits_count: int  # Número de veces que el caché salvó el día.
    
    # --- 3. Eficiencia de Investigación (Research Efficiency) ---
    # Aquí medimos cuánto trabajo "duro" tuvo que hacer el agente.
    questions_researched: int      # Preguntas que NO estaban en caché.
    total_research_iterations: int # Vueltas que dio intentando mejorar.
    
    # --- 4. Costos (LLM Usage) ---
    # Aquí medimos el dinero.
    llm_calls: Dict[str, int]  # {"analysis_llm": X, "research_llm": Y}
    
    # --- 5. Estructura (Workflow Structure) ---
    sub_question_count: int
    execution_path: str  # Resumen del camino tomado.


class WorkflowState(TypedDict):
    """
    State structure for agentic workflow orchestration, integrating semantic caching and quality control.

    Manages the full query lifecycle, including cache traceability, research iterations, and detailed performance metrics.
    """

    # --- 1. Para "Pensar y Dividir" (Gestión de la Consulta) ---
    # El agente no responde de una vez. Primero rompe el problema.
    original_query: str      # Lo que preguntó el usuario.
    sub_questions: List[str] # La lista de tareas en las que dividió el problema.
    sub_answers: Dict[str, str] # Las respuestas parciales que va encontrando.
    final_response: Optional[str] # La respuesta final pulida.

    # --- 2. Para tener "Memoria Fotográfica" (Caché Semántico) ---
    # El agente necesita saber qué ya sabe para no trabajar doble.
    cache_hits: Dict[str, bool] # ¿Encontré esto en memoria? (Sí/No).
    cache_confidences: Dict[str, float] # ¿Qué tan seguro estoy? (0.0 a 1.0).
    cache_enabled: bool  # Interruptor para apagar la memoria (A/B testing).

    # --- 3. Para ser "Autocrítico y Persistente" (Investigación y Calidad) ---
    # Esta es la parte más "inteligente". El agente se evalúa a sí mismo.
    research_iterations: Dict[str, int]  # Cuántas veces ha intentado responder lo mismo.
    max_research_iterations: int
    research_quality_scores: Dict[str, float]  # La nota que se pone a sí mismo.
    research_feedback: Dict[str, str]  # La corrección que se hace a sí mismo.
    current_research_strategy: Dict[str, str]  # Qué método está usando (ej. "Búsqueda general").

    # --- 4. Para saber "Dónde está y Qué hizo" (Observabilidad) ---
    # Necesitas esto para depurar y mostrarle al usuario qué está pasando.
    execution_path: List[str] # El historial de pasos tomados.
    active_sub_question: Optional[str]

    # Consolidated metrics tracking
    metrics: WorkflowMetrics # Tiempos exactos de cuánto tardó cada paso.
    timestamp: str
    comparison_mode: bool  # For cache vs no-cache comparison

    # LLM usage tracking for ROI analysis
    llm_calls: Dict[str, int]  # Cuánto dinero estás gastando (cuenta las llamadas).
    
    # RAG Trace Visualization
    trace_steps: List[Dict[str, Any]]  # Los detalles paso a paso para la UI.


def initialize_metrics() -> WorkflowMetrics:
    """
    Genera una estructura de métricas inicializada con valores por defecto.

    Crea un diccionario WorkflowMetrics con todos los contadores numéricos en cero
    y las colecciones vacías, proporcionando un estado base seguro para comenzar
    el seguimiento del rendimiento del flujo de trabajo.

    Returns:
        WorkflowMetrics: Un diccionario de métricas con valores iniciales (latencia 0.0, conteos 0, etc.).
    """

    return {
        "total_latency": 0.0,          # Empieza el reloj en 0
        "decomposition_latency": 0.0,  # Aún no hemos pensado nada
        "cache_latency": 0.0,          # Aún no hemos buscado en caché
        "research_latency": 0.0,       # Aún no hemos investigado
        "synthesis_latency": 0.0,      # Aún no hemos escrito la respuesta
        "cache_hit_rate": 0.0,         # Asumimos fracaso hasta demostrar éxito
        "cache_hits_count": 0,         # Cero aciertos por ahora
        "questions_researched": 0,     # Nada investigado aún
        "total_research_iterations": 0,# Ninguna vuelta dada
        "llm_calls": {},               # Cartera vacía, aún no gastamos
        "sub_question_count": 0,       # Aún no sabemos en cuántas partes dividir
        "execution_path": "",          # El camino está virgen
    }


def update_metrics(current_metrics: WorkflowMetrics, **updates) -> WorkflowMetrics:
    """
    Actualiza el estado de las métricas del flujo de trabajo con nuevos valores.

    Realiza una actualización segura creando una copia de las métricas originales.
    Maneja de forma especial el campo 'llm_calls', fusionando los diccionarios 
    en lugar de sobrescribirlos, para preservar el historial de llamadas acumuladas.

    Args:
        current_metrics (WorkflowMetrics): El diccionario de métricas actual.
        **updates: Argumentos clave-valor con las métricas a actualizar 
                   (ej. decomposition_latency=120.5).

    Returns:
        WorkflowMetrics: Una nueva instancia del diccionario con los valores actualizados.
    """
    # 1. SEGURIDAD: Crea una copia para no dañar los datos originales
    updated = current_metrics.copy()
    
    for key, value in updates.items():
        # 2. INTELIGENCIA: Si es el contador de costos (llm_calls)...
        if key == "llm_calls" and isinstance(value, dict):
            # ...FUSIONA los diccionarios. {A:5} + {B:3} = {A:5, B:3}
            updated["llm_calls"] = {**updated["llm_calls"], **value}
        else:
            # 3. SIMPLEZA: Para lo demás, actualiza el valor directo
            updated[key] = value
    return updated