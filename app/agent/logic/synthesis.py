from typing import List, Dict
from app.agent.prompts import SYNTHESIS_PROMPT

def format_qa_pairs(sub_questions: List[str], sub_answers: Dict[str, str]) -> str:
    qa_pairs = []
    for sq in sub_questions:
        if sq in sub_answers:
            qa_pairs.append(f"Q: {sq}\nA: {sub_answers[sq]}")
    return "\n\n".join(qa_pairs)

def build_synthesis_prompt(query: str, qa_pairs_text: str) -> str:
    return SYNTHESIS_PROMPT.format(query=query, qa_pairs_text=qa_pairs_text)
