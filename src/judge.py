"""Juge LLM pour l'exactitude (0-3). Retourne None en mode MOCK ou si la référence est encore à compléter."""
from . import prompts
from .common import extract_json


def juger(question, reference, reponse, llm):
    if llm.mock or not reference or reference.upper().startswith("TODO"):
        return None
    r = llm.complete(prompts.JUDGE, [{"role": "user", "content": f"QUESTION: {question}\nRÉFÉRENCE: {reference}\nRÉPONSE: {reponse}"}], max_tokens=200)
    s = (extract_json(r.text) or {}).get("score")
    return int(s) if s in (0, 1, 2, 3) else None
