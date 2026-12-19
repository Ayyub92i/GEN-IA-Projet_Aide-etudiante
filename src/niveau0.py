"""Niveau 0 : LLM seul, sans documents ni outils (référence)."""
import re
from . import prompts


def infer_statut(text):
    t = text.lower()
    if re.search(r"je ne sais pas|je n'ai pas (cette )?information|pas d'information", t):
        return "inconnu"
    if "?" in text and len(text) < 300:
        return "precision"
    return "reponse"


def run(question, ctx, temperature=0.0, **_):
    r = ctx.llm.complete(prompts.N0, [{"role": "user", "content": question}], temperature=temperature)
    return {"statut": infer_statut(r.text), "texte": r.text, "citations": [], "retrieved": [], "tools_used": [], "evidence": ""}
