"""Les 3 outils de l'agent : recherche, simulateur d'estimation, enregistrement d'un résumé."""
import json, os, datetime
from .common import extract_json
from . import prompts


def estimer_aides(baremes, echelon=None, loyer=None, zone=None, situation="seul",
                  ressources_annuelles=None, type_logement="non_meuble", **_):
    """Calcul DÉTERMINISTE (le LLM ne calcule rien). Barèmes lus dans config/baremes.json."""
    manquantes, hyp, out = [], [], {}
    if echelon is None:
        manquantes.append("echelon")
    if loyer is None:
        manquantes.append("loyer")
    if zone is None:
        manquantes.append("zone")
    out["avertissements"] = ["Estimation indicative, à confirmer sur les simulateurs officiels (CAF, CROUS)."]
    if baremes.get("_statut_apl") != "VERIFIE":
        out["avertissements"].append("Aide au logement : formule SIMPLIFIÉE (plafonds de loyer CAF, participation calibrée de façon approximative). Utiliser le simulateur CAF pour un montant fiable.")
    if baremes.get("_statut_bourse") != "VERIFIE":
        out["avertissements"].append("Barème de bourse non vérifié.")
    # Bourse
    if echelon is not None:
        a = baremes["bourse_annuelle"].get(str(echelon).lower())
        if a is None:
            manquantes.append(f"bareme_bourse_echelon_{echelon}")
        else:
            out["bourse_annuelle"] = a
            out["bourse_mensuelle"] = round(a / baremes["bourse_mois_versement"], 2)
            hyp.append(f"bourse versée en {baremes['bourse_mois_versement']} mensualités (hors vacances d'été), métropole")
    # Aide au logement (formule simplifiée)
    if loyer is not None and zone is not None:
        apl = baremes["apl"]
        plafond = apl["plafond_loyer"].get(str(zone), {}).get(situation)
        if plafond is None:
            manquantes.append("plafond_loyer")
        else:
            retenu = min(loyer, plafond)
            if ressources_annuelles is None:
                ressources_annuelles = apl["ressources_forfaitaires_etudiant"]
                hyp.append(f"ressources forfaitaires étudiant: {ressources_annuelles} €/an")
            pp = apl["p0"] + apl["taux"] * max(0.0, ressources_annuelles / 12 - apl["seuil_mensuel"])
            aide = max(0.0, retenu + apl["charges_forfait"] - pp)
            out["aide_logement_mensuelle"] = round(aide, 2)
            out["aide_logement_fourchette"] = [round(aide * 0.85, 2), round(aide * 1.15, 2)]
            hyp += [f"loyer retenu {retenu} € (plafond {plafond} €)", "formule simplifiée, ±15 %"]
            if loyer > plafond:
                hyp.append("loyer supérieur au plafond: l'excédent n'est pas pris en compte")
    out["hypotheses"] = hyp
    out["donnees_manquantes"] = manquantes
    return out


class Toolbox:
    def __init__(self, ctx, rerank=False):
        self.ctx, self.rerank = ctx, rerank
        self.seen = {}        # id -> texte (preuves disponibles)
        self.searches = []    # ids retournés à chaque recherche
        self.used = []        # noms d'outils appelés
        self.evidence = []    # sorties d'outils (texte) pour la vérification

    def call(self, name, args):
        self.used.append(name)
        try:
            if name == "rechercher_fiches":
                return self.rechercher_fiches(**args)
            if name == "estimer_aides":
                r = estimer_aides(self.ctx.baremes, **args)
                self.evidence.append(json.dumps(r, ensure_ascii=False))
                return r
            if name == "enregistrer_resume":
                return self.enregistrer_resume(**args)
        except TypeError as e:
            return {"erreur": f"arguments invalides: {e}"}
        return {"erreur": f"outil inconnu: {name}"}

    def rechercher_fiches(self, requete, k=5):
        r = self.ctx.retriever
        hits = r.search(requete, 20) if self.rerank else r.search(requete, int(k))
        if self.rerank:
            hits = rerank(requete, hits, self.ctx.llm)[: int(k)]
        for h in hits:
            self.seen[h["id"]] = h["texte"]
        self.searches.append([h["id"] for h in hits])
        return [{"id": h["id"], "fiche": h["fiche"], "section": h["section"], "url": h["url"], "texte": h["texte"][:900]} for h in hits]

    def enregistrer_resume(self, resume):
        if not self.ctx.confirm(resume):       # confirmation avant action irréversible
            return {"enregistre": False, "raison": "l'utilisateur n'a pas confirmé"}
        os.makedirs(os.path.dirname(self.ctx.memoire_path) or ".", exist_ok=True)
        with open(self.ctx.memoire_path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"date": datetime.datetime.now().isoformat(timespec="seconds"), "resume": resume}, ensure_ascii=False) + "\n")
        return {"enregistre": True}


def rerank(question, hits, llm):
    """Reranking par LLM (note 0-3 par passage, en un seul appel). Ordre initial conservé à note égale."""
    body = "\n\n".join(f"[{h['id']}] {h['texte'][:500]}" for h in hits)
    r = llm.complete(prompts.RERANK, [{"role": "user", "content": f"QUESTION: {question}\n\nPASSAGES:\n{body}"}], max_tokens=400)
    sc = (extract_json(r.text) or {}).get("scores", {})
    return sorted(hits, key=lambda h: (-float(sc.get(h["id"], 0) or 0), h["rang"]))
