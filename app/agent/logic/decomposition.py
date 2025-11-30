from typing import List, Dict, Any
from app.agent.prompts import DECOMPOSITION_PROMPT

def build_decomposition_prompt(query: str) -> str:
    """
    Construir el texto completo del prompt que se enviara al LLM, insertando
    la pregunta del usuario en la plantilla.
    es decir que esta funcion toma la plantilla y la rellena.

    Args:
        query (str): La pregunta del usuario

    Returns:
        str: Un string completo con las instrucciones + la pregunta del usuario
    """
    return DECOMPOSITION_PROMPT.format(query=query)

def parse_decomposition_response(response_content: str, original_query: str) -> List[str]:
    """
    Procesa y limpia la respuesta del LLM para extraer una lista de sub-preguntas válidas.

    Analiza el texto crudo, elimina numeraciones (1., -), filtra líneas vacías y aplica
    reglas de negocio como limitar el máximo de preguntas a 4. Si la descomposición no
    es válida o necesaria, retorna la pregunta original.

    Args:
        response_content (str): Texto crudo devuelto por el LLM.
        original_query (str): Pregunta original del usuario para usar como respaldo.

    Returns:
        List[str]: Lista de preguntas limpias (máximo 4).
    """
    content = response_content.strip()

    if content == "SINGLE QUESTION":
        return [original_query]
    
    sub_questions = [
        line.strip()
        for line in content.split("\n")
        if line.strip()
        and not line.strip().startswith(("1.", "2.", "3.", "4.", "-", "*"))
        and line.strip() != "SINGLE QUESTION"
    ]

    if not sub_questions or len(sub_questions) == 1:
        return [original_query]
    elif len(sub_questions) > 4:
        return sub_questions[:4]
    
    return sub_questions

def initialize_research_state(sub_questions: List[str]) -> Dict[str, Any]:
    """
    Inicializa las estructuras de datos necesarias para rastrear el progreso 
    de la investigación de cada sub-pregunta.

    Crea diccionarios para monitorear iteraciones, puntajes de calidad, feedback y 
    estrategias de búsqueda individuales para cada pregunta en la lista.

    Args:
        sub_questions (List[str]): Lista de sub-preguntas generadas por la descomposición.

    Returns:
        Dict[str, Any]: Un diccionario con las claves 'research_iterations', 
        'research_quality_scores', 'research_feedback' y 'current_research_strategy',
        donde cada una mapea cada sub-pregunta a su valor inicial por defecto.
    """
    return {
        "research_iterations": {sq: 0 for sq in sub_questions},
        "research_quality_scores": {sq: 0.0 for sq in sub_questions},
        "research_feedback": {sq: "" for sq in sub_questions},
        "current_research_strategy": {sq: "initial" for sq in sub_questions}
    }
