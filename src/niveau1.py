"""Niveau 1 : RAG (passages numérotés, citations, droit de dire « je ne sais pas »)."""
from . import prompts
from .common import extract_json


def format_passages(hits):
    return "\n\n".join(f"[{h['id']}] ({h['fiche']} – {h['section']})\n{h['texte']}" for h in hits)


def run(question, ctx, mode="hybrid", k=5, seuil=0.0, temperature=0.0, **_):
    hits = ctx.retriever.search(question, k, mode)
    ids = [h["id"] for h in hits]
    cov = ctx.retriever.coverage(question, hits)
    if cov < seuil:   # pré-filtre : rien ne ressemble à la question -> abstention sans appel LLM
        return {"statut": "inconnu", "texte": "Je ne sais pas : cette information n'apparaît pas dans les fiches consultées.",
                "citations": [], "retrieved": ids, "tools_used": [], "evidence": "", "coverage": cov}
    r = ctx.llm.complete(prompts.RAG, [{"role": "user", "content": f"PASSAGES:\n{format_passages(hits)}\n\nQUESTION: {question}"}],
                         temperature=temperature)
    d = extract_json(r.text) or {"statut": "reponse", "texte": r.text, "citations": []}
    return {"statut": d.get("statut", "reponse"), "texte": d.get("texte", ""), "citations": d.get("citations", []),
            "retrieved": ids, "tools_used": [], "evidence": format_passages(hits), "coverage": cov}
