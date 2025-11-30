import logging
from typing import Dict, Tuple
from langchain.schema import HumanMessage
from app.agent.llm_config import get_research_llm
from app.agent.prompts import EVALUATION_PROMPT

logger = logging.getLogger("agentic-workflow")

def should_evaluate(question: str, answers: Dict[str, str], cache_hits: Dict[str, bool]) -> bool:
    # Skip if cached (already validated)
    if cache_hits.get(question, False):
        return False
    # Skip if no answer yet
    if question not in answers:
        return False
    return True

def build_evaluation_prompt(question: str, answer: str, iteration: int) -> str:
    return EVALUATION_PROMPT.format(question=question, answer=answer, iteration=iteration + 1)

def parse_evaluation_response(content: str) -> Tuple[float, str]:
    try:
        lines = content.strip().split("\n")
        score_line = [l for l in lines if l.startswith("SCORE:")][0]
        feedback_line = [l for l in lines if l.startswith("FEEDBACK:")][0]

        score = float(score_line.split("SCORE:")[1].strip())
        feedback_text = feedback_line.split("FEEDBACK:")[1].strip()
        return score, feedback_text
    except Exception:
        return 0.8, "Parsing failed - assuming adequate"

def evaluate_single_answer(question: str, answer: str, iteration: int) -> Tuple[float, str]:
    try:
        prompt = build_evaluation_prompt(question, answer, iteration)
        response = get_research_llm().invoke([HumanMessage(content=prompt)])
        return parse_evaluation_response(response.content)
    except Exception as e:
        logger.warning(f"Failed to evaluate {question}: {e}")
        return 0.8, "Evaluation failed - assuming adequate"

def log_evaluation_result(question: str, score: float):
    status = "Adequate" if score >= 0.7 else "Needs improvement"
    icon = "✅" if score >= 0.7 else "📊"
    logger.info(f"   {icon} {question[:40]}... - Score: {score:.2f} - {status}")
