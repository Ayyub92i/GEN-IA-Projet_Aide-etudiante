"""Niveau 3 : reranking des passages + contrôle des citations/affirmations.
Variantes isolées (un changement à la fois) : rerank=True/verify=False, rerank=False/verify=True, les deux."""
import re
from . import prompts
from .common import extract_json
from . import niveau2_agent


def _valeurs(s):
    """Valeurs numériques >= 10 d'un texte (formats français : '3 828', '382,80', '382.8')."""
    out = []
    for m in re.findall(r"\d+(?:[ \u00a0\u202f]\d{3})*(?:[.,]\d+)?", s):
        try:
            out.append(float(re.sub(r"[ \u00a0\u202f]", "", m).replace(",", ".")))
        except ValueError:
            pass
    return [v for v in out if v >= 10]


def _soutenu(v, ev_vals):
    return any(abs(v - w) <= max(0.51, 0.005 * w) for w in ev_vals)   # arrondis acceptés


def verifier(question, res, ctx):
    """Renvoie la liste des problèmes détectés (vide = OK)."""
    pb = []
    if res["statut"] != "reponse":
        return pb
    seen = set(res["retrieved"])
    for c in res["citations"]:
        if c not in seen:
            pb.append(f"citation {c} absente des passages récupérés")
    if not res["citations"]:
        pb.append("aucune citation")
    evv = _valeurs(res["evidence"] + " " + question)
    for v in sorted({v for v in _valeurs(res["texte"]) if not _soutenu(v, evv)}):
        pb.append(f"nombre {v:g} absent des preuves")
    r = ctx.llm.complete(prompts.VERIF, [{"role": "user", "content": f"PREUVES:\n{res['evidence'][:20000]}\n\nRÉPONSE:\n{res['texte']}"}], max_tokens=500)
    d = extract_json(r.text) or {}
    if d.get("ok") is False:
        pb += [str(x) for x in d.get("problemes", [])]
    return pb


def run(question, ctx, rerank=True, verify=True, temperature=0.3, **_):
    res = niveau2_agent.run(question, ctx, rerank=rerank, temperature=temperature)
    res["verif"] = []
    if not verify:
        return res
    pb = verifier(question, res, ctx)
    res["verif"] = pb
    if pb:
        r = ctx.llm.complete(prompts.REGEN, [{"role": "user", "content": f"PREUVES:\n{res['evidence'][:20000]}\n\nQUESTION: {question}\n\nRÉPONSE PRÉCÉDENTE: {res['texte']}\n\nPROBLÈMES: {pb}"}], temperature=0.0)
        d = extract_json(r.text) or {}
        new = dict(res, statut=d.get("statut", "inconnu"), texte=d.get("texte", ""), citations=d.get("citations", []))
        if verifier(question, new, ctx):   # toujours des problèmes -> abstention plutôt qu'une réponse non fiable
            new.update(statut="inconnu", texte="Je ne sais pas : je n'ai pas pu vérifier cette réponse dans les fiches.", citations=[])
        res = new
        res["verif"] = pb
    return res
