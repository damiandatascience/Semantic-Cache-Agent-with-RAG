import logging
from langchain.schema import HumanMessage
from langgraph.prebuilt import create_react_agent
from app.agent.llm_config import get_research_llm
from app.agent.tools import search_knowledge_base
from app.agent.prompts import RESEARCH_AGENT_SYSTEM_PROMPT, RESEARCH_RETRY_PROMPT

logger = logging.getLogger("agentic-workflow")

def perform_research(cache_hits, sub_answers, research_iterations, current_strategies, feedback):
    """
    Ejecuta la lógica de investigación utilizando un agente ReAct.
    Maneja la adaptación de estrategias y el bucle de preguntas.
    """
    questions_researched = 0
    research_llm_calls = 0
    
    # 1. Crear el agente
    research_llm = get_research_llm()
    researcher_agent = create_react_agent(
        model=research_llm, 
        tools=[search_knowledge_base],
        prompt=RESEARCH_AGENT_SYSTEM_PROMPT  
    )

    # 2. Iterar sobre las preguntas
    for sub_question, is_cached in cache_hits.items():
        if not is_cached:  # Research cache misses or inadequate previous research
            current_iteration = research_iterations.get(sub_question, 0)
            strategy = current_strategies.get(sub_question, "initial")

            logger.info(
                f"🔬 Researching: '{sub_question[:50]}...' (iteration {current_iteration + 1}, strategy: {strategy})"
            )

            # 3. Adaptar estrategia (Prompt dinámico)
            research_prompt = sub_question
            if current_iteration > 0 and feedback.get(sub_question):
                # AQUÍ ESTÁ EL CAMBIO: Usamos la constante y rellenamos los huecos
                research_prompt = RESEARCH_RETRY_PROMPT.format(
                    feedback=feedback[sub_question],
                    question=sub_question
                )

            # 4. Invocar al agente
            try:
                research_result = researcher_agent.invoke(
                    {"messages": [HumanMessage(content=research_prompt)]}
                )
                # ReAct agent hace múltiples llamadas internas, contamos +1 por la invocación principal
                research_llm_calls += 1 

                if research_result and "messages" in research_result:
                    answer = research_result["messages"][-1].content
                    sub_answers[sub_question] = answer
                    questions_researched += 1

                    # Actualizar contadores
                    research_iterations[sub_question] = current_iteration + 1
                    current_strategies[sub_question] = f"iteration_{current_iteration + 1}"

                    logger.info(f"   ✅ Research complete (iteration {current_iteration + 1}): '{answer[:60]}...'")
                else:
                    logger.warning(f"   ❌ No response from researcher for: {sub_question}")
                    sub_answers[sub_question] = (
                        "I couldn't find specific information about this. Please contact support for detailed assistance."
                    )
            
            except Exception as e:
                logger.error(f"   ❌ Error researching '{sub_question}': {e}")
                # No rompemos el bucle, intentamos la siguiente pregunta
                sub_answers[sub_question] = "Error during research phase."

    return sub_answers, research_iterations, current_strategies, questions_researched, research_llm_calls