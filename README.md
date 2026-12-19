# Assistant sur les aides financières étudiantes — Projet IA Générative (parcours Texte)

Système en 4 niveaux, évalué avec le même protocole (45 cas fixés avant le niveau 1).

| Niveau | Fichier | Contenu |
|---|---|---|
| 0 | `src/niveau0.py` | LLM seul (même modèle, même prompt de base) |
| 1 | `src/niveau1.py` | RAG : BM25 + dense + fusion RRF, citations, abstention |
| 2 | `src/niveau2_agent.py`, `src/tools.py` | Agent, 3 outils : `rechercher_fiches`, `estimer_aides`, `enregistrer_resume` (avec confirmation) |
| 3 | `src/niveau3.py` | Reranking par LLM + vérification des citations/chiffres (variantes isolables) |

**Composants écrits sans framework :** BM25 et TF-IDF (`src/bm25.py`), fusion RRF (`src/retriever.py`), boucle d'agent (`src/niveau2_agent.py`), simulateur (`src/tools.py`).

## Installation
```bash
pip install -r requirements.txt
# Clé et modèle : copier .env.example en .env (déjà dans .gitignore, ne jamais le versionner) et le remplir.
# Fournisseurs gérés : API compatible OpenAI (LLM_BASE_URL + LLM_API_KEY + LLM_MODEL), Anthropic (ANTHROPIC_API_KEY),
# ou mode MOCK sans clé (test du code uniquement). Même modèle pour tous les niveaux.
```

## Relancer toute la chaîne
```bash
# 1) Données : remplir data/sources.csv (titre,url — ~30 fiches service-public.fr), puis
python -m src.ingestion --sources data/sources.csv --out data/passages.jsonl
#    (pour tester le code sans les fiches : python -m src.ingestion --demo)

# 2) Barèmes : remplir config/baremes.json depuis les fiches (statut -> VERIFIE)

# 3) Évaluation : mêmes 45 questions pour tous les niveaux et variantes
python eval.py run --levels 0 1:bm25 1:dense 1:hybrid 2 3:rerank 3:verify 3 --trials 3
python eval.py summary              # -> results/summary.md (tous les chiffres du rapport)

# 4) Démo (vidéo)
python app.py --niveau 2
pytest -q
```
`results.csv` : une ligne par essai (date, niveau/variante, question, essai, statut, recall@5, citations, exactitude, tokens, latence). Le backend d'embeddings (`st` ou `hash`) et le modèle sont enregistrés dans chaque ligne.

## Protocole
- `eval/questions.jsonl` : 45 cas (20 réponse dans les fiches, 12 multi-étapes, 7 sans réponse, 6 ambigus), écrits le 12/12/2026 **avant** de lancer le niveau 1. Toute modification ultérieure doit être datée et justifiée (champ `note`).
- Exactitude (0-3) : juge LLM avec la grille du sujet, uniquement si `reponse_reference` est renseignée. Vérifier à la main un échantillon.
- Réussite d'une tâche = bon statut (réponse / « je ne sais pas » / précision) + outils attendus utilisés + exactitude ≥ 2. `pass^3` = réussite aux 3 essais (niveaux 2 et 3, température 0,3 sur les essais 2 et 3).
- Un changement à la fois : variantes `1:bm25 / 1:dense / 1:hybrid` puis `3:rerank / 3:verify / 3`.

## Reproduire les résultats
```powershell
python -m venv .venv ; .venv\Scripts\activate ; pip install -r requirements.txt
Copy-Item .env.example .env        # puis y mettre la clé API fournie (jamais versionnée) et LLM_MIN_TOKENS=4000
python -m src.ingestion --sources data/sources.csv --out data/passages.jsonl   # une seule fois : fige les ids P001...
.\run_final.ps1                    # évaluation complète (~3 h) -> results.csv + results/summary.md
```
- Données : 22 fiches service-public.gouv.fr (licence Etalab 2.0), 169 passages, ~24 000 mots, collectées le 12/12/2026 (`data/passages.jsonl`).
- Jeu de test : `eval/questions.jsonl` (45 cas, écrits le 12/12/2026 avant toute mesure ; modifications datées dans le champ `note`).
- Modèle : celui du fichier `.env` (`gpt-6-luna`, clé fournie par l'enseignant : coût pour l'équipe = 0 €, tokens mesurés dans `results.csv`). Embeddings : backend indiqué dans la colonne `backend` de `results.csv`.
- `python eval.py summary` recalcule tous les chiffres du rapport depuis `results.csv`.

## Limites connues
- Simulateur d'aide au logement simplifié (plafonds CAF réels, participation calibrée sur des exemples) : estimation indicative.
- L'extraction n'a pas conservé les tableaux des fiches : les montants par échelon de bourse viennent de `config/baremes.json` (source F12214), pas des passages.
- Juge LLM = même famille de modèle que le système évalué : biais possible, échantillon vérifié à la main.