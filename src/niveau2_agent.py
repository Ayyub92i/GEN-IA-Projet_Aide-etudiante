"""Niveau 2 : agent à 3 outils. Boucle écrite sans framework (protocole JSON, indépendant du fournisseur)."""
import json
from . import prompts
from .common import extract_json
from .tools import Toolbox


def run(question, ctx, max_steps=6, temperature=0.3, rerank=False, history=None, **_):
    tb = Toolbox(ctx, rerank=rerank)
    messages = list(history or []) + [{"role": "user", "content": question}]
    trace, bad = [], 0
    for step in range(max_steps + 1):
        r = ctx.llm.complete(prompts.AGENT, messages, temperature=temperature)
        d = extract_json(r.text)
        messages.append({"role": "assistant", "content": r.text})
        if d is None:
            bad += 1
            if bad > 2:
                break
            messages.append({"role": "user", "content": "Réponds uniquement avec un objet JSON valide."})
            continue
        if d.get("action") == "final":
            return _out(d, tb, trace)
        if d.get("action") == "outil":
            if len(tb.used) >= max_steps:
                messages.append({"role": "user", "content": "Limite d'outils atteinte : donne ta réponse finale (action final)."})
                continue
            obs = tb.call(d.get("outil", ""), d.get("args", {}) or {})
            trace.append({"outil": d.get("outil"), "args": d.get("args"), "obs_apercu": json.dumps(obs, ensure_ascii=False)[:300]})
            messages.append({"role": "user", "content": "OBSERVATION: " + json.dumps(obs, ensure_ascii=False)})
        else:
            messages.append({"role": "user", "content": "Action inconnue. Utilise 'outil' ou 'final'."})
    return _out({"statut": "inconnu", "texte": "Je n'ai pas réussi à conclure.", "citations": []}, tb, trace)


def _out(d, tb, trace):
    return {"statut": d.get("statut", "reponse"), "texte": d.get("texte", ""), "citations": d.get("citations", []),
            "retrieved": [i for s in tb.searches for i in s], "tools_used": list(tb.used),
            "evidence": "\n\n".join([f"[RÉSULTAT OUTIL] {t}" for t in tb.evidence] + [f"[{i}] {t}" for i, t in tb.seen.items()]), "trace": trace}
