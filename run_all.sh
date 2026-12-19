#!/usr/bin/env bash
# Rejoue toute la chaîne. Prérequis : pip install -r requirements.txt ; export ANTHROPIC_API_KEY=...
set -e
python -m src.ingestion --sources data/sources.csv --out data/passages.jsonl
python annotate.py            # propose des passages 'or' -> valider à la main dans eval/questions.jsonl (ou --apply)
python -m pytest -q tests
rm -f results.csv
python eval.py run --levels 0 1:bm25 1:dense 1:hybrid 2 3:rerank 3:verify 3 --trials 3
python eval.py summary
