# Lance toute l'évaluation (environ 3 h). Usage (PowerShell, venv actif) :  .\run_final.ps1
# Si ça s'interrompt : relancer seulement les lignes manquantes (results.csv s'enrichit, le résumé prend le dernier run de chaque niveau).
if (-not (Test-Path .env)) { throw ".env manquant (voir .env.example)" }
if (-not (Test-Path data\passages.jsonl)) { throw "data\passages.jsonl manquant : lancer l'ingestion (ne PAS la relancer ensuite : les ids des passages changeraient)" }
Remove-Item results.csv -ErrorAction SilentlyContinue
python eval.py run --levels 0 1:bm25 1:dense 1:hybrid --trials 1
python eval.py run --levels 2 --trials 3
python eval.py run --levels 3 --trials 3
python eval.py run --levels 3:rerank 3:verify --trials 1     # optionnel : isole l'apport du reranking et de la vérification
python eval.py summary