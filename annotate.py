"""Aide à l'annotation des passages 'or' (passages_or) : propose les 3 meilleurs passages BM25 pour
chaque question de type reponse/multi, à VALIDER à la main.
  python annotate.py            -> affiche les candidats et écrit eval/gold_candidates.json
  python annotate.py --apply    -> copie dans questions.jsonl les candidats (champ passages_or), marqués 'auto'
Relire ensuite chaque question (champ note : 'passages_or valides a la main') avant de lancer l'évaluation."""
import json, sys
from src.retriever import Retriever
r = Retriever("data/passages.jsonl")
qs = [json.loads(l) for l in open("eval/questions.jsonl", encoding="utf-8")]
cands = {}
for q in qs:
    if q["categorie"] not in ("reponse", "multi"):
        continue
    ref = "" if q["reponse_reference"].startswith("TODO") else q["reponse_reference"]
    hits = r.search(q["question"] + " " + ref, 3, "bm25")
    cands[q["id"]] = [h["id"] for h in hits]
    print(f"\n{q['id']} {q['question']}")
    for h in hits:
        print(f"   [{h['id']}] {h['fiche']} – {h['section']}: {h['texte'][:110]}...")
json.dump(cands, open("eval/gold_candidates.json", "w"), indent=1)
if "--apply" in sys.argv:
    for q in qs:
        if q["id"] in cands and not q["passages_or"]:
            q["passages_or"] = cands[q["id"]][:2]
            q["note"] = (q.get("note", "") + " | passages_or proposes automatiquement (a valider a la main)").strip(" |")
    open("eval/questions.jsonl", "w", encoding="utf-8").write("\n".join(json.dumps(q, ensure_ascii=False) for q in qs) + "\n")
    print("\npassages_or écrits (À VALIDER).")
