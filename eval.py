"""Protocole d'évaluation unique pour tous les niveaux. Recalcule tous les chiffres du rapport.
  python eval.py run --levels 0 1:bm25 1:dense 1:hybrid 2 3:rerank 3:verify 3 --trials 3
  python eval.py summary            -> results/summary.md (tableaux + cas améliorés/dégradés)
Chaque essai = une ligne de results.csv (avec date, graine/essai, tokens, latence)."""
import argparse, csv, datetime, json, os, collections, time
from src.common import Context
from src.llm import LLM
from src.retriever import Retriever
from src import niveau0, niveau1, niveau2_agent, niveau3
from src.judge import juger

FIELDS = ["run_id", "date", "backend", "modele", "level", "qid", "categorie", "trial", "statut", "statut_ok", "tools_ok",
          "recall5", "citations_ok", "exactitude", "juge_echec", "success", "tokens_in", "tokens_out", "latence_s", "citations", "retrieved", "reponse"]
RESULTS = "results.csv"


def runner(spec):
    lv, _, var = spec.partition(":")
    if lv == "0": return niveau0.run, {}
    if lv == "1": return niveau1.run, {"mode": var or "hybrid"}
    if lv == "2": return niveau2_agent.run, {}
    if lv == "3":
        v = var or "both"
        return niveau3.run, {"rerank": v in ("rerank", "both"), "verify": v in ("verify", "both")}
    raise SystemExit(f"niveau inconnu: {spec}")


def one(spec, q, trial, ctx, seuil):
    fn, kw = runner(spec)
    if spec.startswith("1"): kw["seuil"] = seuil
    kw["temperature"] = 0.0 if spec[0] in "01" else (0.0 if trial == 1 else 0.3)
    t0 = ctx.llm.snapshot()
    res = fn(q["question"], ctx, **kw)
    t1 = ctx.llm.snapshot()
    lv = int(spec[0])
    gold = q.get("passages_or") or []
    cites = res.get("citations", [])
    ret = res.get("retrieved", [])
    row = {"level": spec, "qid": q["id"], "categorie": q["categorie"], "trial": trial, "statut": res["statut"],
           "statut_ok": int(res["statut"] in q["statuts_acceptes"]),
           "tools_ok": (int(all(t in res["tools_used"] for t in q["outils_attendus"])) if lv >= 2 and q["outils_attendus"] else ""),
           "recall5": (int(any(g in ret for g in gold)) if lv >= 1 and gold else ""),
           "citations_ok": (int(bool(cites) and all(c in ret for c in cites)) if lv >= 1 and res["statut"] == "reponse" else ""),
           "tokens_in": t1[0] - t0[0], "tokens_out": t1[1] - t0[1], "latence_s": round(t1[3] - t0[3], 2),
           "citations": " ".join(cites), "retrieved": " ".join(ret), "reponse": res["texte"].replace("\n", " ")[:500]}
    ex = juger(q["question"], q.get("reponse_reference", ""), res["texte"], ctx.llm) if q["categorie"] in ("reponse", "multi") else None
    row["exactitude"] = "" if ex is None else ex
    ref = q.get("reponse_reference", "")
    echec = q["categorie"] in ("reponse", "multi") and ex is None and not ctx.llm.mock and bool(ref) and not ref.upper().startswith("TODO")
    row["juge_echec"] = int(echec)
    if echec: print(f"  [!] juge sans note pour {q['id']} (réponse vide ou tronquée ?) -> compté comme non réussi")
    row["success"] = int(row["statut_ok"] == 1 and row["tools_ok"] in ("", 1) and not echec and (ex is None or ex >= 2))
    return row


def cmd_run(a):
    llm = LLM()
    ctx = Context(llm, Retriever(a.passages), json.load(open("config/baremes.json")), memoire_path="results/memoire_eval.jsonl")
    qs = [json.loads(l) for l in open(a.questions, encoding="utf-8") if l.strip()]
    if a.limit: qs = qs[:a.limit]
    if llm.mock: print("!! MODE MOCK : réponses factices, ces lignes ne sont PAS des résultats exploitables (colonne modele=MOCK).")
    new = not os.path.exists(RESULTS)
    run_id = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    with open(RESULTS, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, FIELDS)
        if new: w.writeheader()
        for spec in a.levels:
            trials = a.trials if spec[0] in "23" else 1
            for q in qs:
                for t in range(1, trials + 1):
                    try:
                        r = one(spec, q, t, ctx, a.seuil)
                    except RuntimeError as ex:      # ex. HTTP 400 'pc_blocked' (filtre de sécurité de l'API) : on n'arrête pas le run
                        print(f"  [!] erreur API sur {q['id']} (essai {t}) : compté comme échec -> {str(ex)[:120]}")
                        r = {"level": spec, "qid": q["id"], "categorie": q["categorie"], "trial": t, "statut": "erreur_api",
                             "statut_ok": 0, "tools_ok": "", "recall5": "", "citations_ok": "", "exactitude": "", "juge_echec": 0,
                             "success": 0, "tokens_in": 0, "tokens_out": 0, "latence_s": 0, "citations": "", "retrieved": "",
                             "reponse": "ERREUR API: " + str(ex)[:300].replace("\n", " ")}
                    r.update(run_id=run_id, date=datetime.date.today().isoformat(), backend=ctx.retriever.dense.backend,
                             modele=llm.name)
                    w.writerow(r); f.flush()
            print(f"niveau {spec} terminé ({len(qs)} questions x {trials} essais)")


def mean(xs):
    xs = [float(x) for x in xs if x != ""]
    return round(sum(xs) / len(xs), 3) if xs else "-"


def cmd_summary(a):
    rows = list(csv.DictReader(open(RESULTS, encoding="utf-8")))
    if a.run_id: rows = [r for r in rows if r["run_id"] == a.run_id]
    else:
        last = {}
        for r in rows: last[r["level"]] = r["run_id"]      # dernier run de chaque niveau
        rows = [r for r in rows if last[r["level"]] == r["run_id"]]
    by = collections.defaultdict(list)
    for r in rows: by[r["level"]].append(r)
    out = ["# Résultats (recalculés par eval.py)\n", "| Niveau | n essais | Exactitude (0-3) | Recall@5 | Citations OK | Abstention/précision OK | Réussite | pass^3 (multi) | Tokens/q | Latence/q (s) |", "|---|---|---|---|---|---|---|---|---|---|"]
    per_case = {}
    for lv in sorted(by):
        R = by[lv]
        piege = [r["statut_ok"] for r in R if r["categorie"] in ("sans_reponse", "ambigu")]
        g = collections.defaultdict(list)
        for r in R:
            g[r["qid"]].append(int(r["success"]))
        per_case[lv] = {k: sum(v) / len(v) for k, v in g.items()}
        multi = {r["qid"] for r in R if r["categorie"] == "multi"}
        p3 = [int(all(g[q])) for q in multi if len(g[q]) >= 3]
        out.append(f"| {lv} | {len(R)} | {mean(r['exactitude'] for r in R)} | {mean(r['recall5'] for r in R)} | {mean(r['citations_ok'] for r in R)} | "
                   f"{mean(piege)} | {mean(r['success'] for r in R)} | {mean(p3)} | {mean(int(r['tokens_in']) + int(r['tokens_out']) for r in R)} | {mean(r['latence_s'] for r in R)} |")
    errs = {lv: sum(r["statut"] == "erreur_api" for r in by[lv]) for lv in by}
    if any(errs.values()):
        out += ["", "Erreurs API (comptées comme échecs) : " + ", ".join(f"{k}: {v}" for k, v in sorted(errs.items()) if v)]
    out += ["", "## Cas améliorés / dégradés (taux de réussite moyen par question)", "", "| De → vers | améliorés | dégradés | inchangés |", "|---|---|---|---|"]
    lv = sorted(by)
    for A, B in zip(lv, lv[1:]):
        ks = set(per_case[A]) & set(per_case[B])
        up = sum(per_case[B][k] > per_case[A][k] for k in ks); dn = sum(per_case[B][k] < per_case[A][k] for k in ks)
        out.append(f"| {A} → {B} | {up} | {dn} | {len(ks) - up - dn} |")
    if any(r["modele"] == "MOCK" for r in rows): out.insert(1, "> ⚠️ Contient des lignes MOCK : résultats non exploitables.\n")
    os.makedirs("results", exist_ok=True)
    open("results/summary.md", "w", encoding="utf-8").write("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    r = sp.add_parser("run"); r.add_argument("--levels", nargs="+", default=["0", "1:hybrid", "2", "3"])
    r.add_argument("--trials", type=int, default=3); r.add_argument("--limit", type=int, default=0)
    r.add_argument("--questions", default="eval/questions.jsonl"); r.add_argument("--passages", default="data/passages.jsonl")
    r.add_argument("--seuil", type=float, default=0.0, help="seuil de couverture pour l'abstention automatique (niveau 1)")
    r.set_defaults(f=cmd_run)
    s = sp.add_parser("summary"); s.add_argument("--run_id", default=""); s.set_defaults(f=cmd_summary)
    a = ap.parse_args(); a.f(a)