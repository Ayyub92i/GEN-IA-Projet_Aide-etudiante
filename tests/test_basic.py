import json
from src.bm25 import BM25, TfIdf
from src.common import tokenize, extract_json
from src.retriever import rrf
from src.tools import estimer_aides
from src.ingestion import chunk, extract_sections

B = json.load(open("config/baremes.json"))

def test_bm25_ranking():
    docs = [tokenize(t) for t in ["la bourse sur criteres sociaux", "aide au logement apl", "mobilite internationale"]]
    assert BM25(docs).search(tokenize("apl logement"), 1)[0][0] == 1
    assert TfIdf(docs).search(tokenize("mobilité"), 1)[0][0] == 2

def test_rrf():
    assert rrf([[1, 2, 3], [2, 1, 3]])[0][0] in (1, 2)

def test_extract_json():
    assert extract_json('blabla {"a": 1} fin') == {"a": 1}
    assert extract_json("rien") is None

def test_simulateur_manquant():
    assert "zone" in estimer_aides(B, echelon=3, loyer=400)["donnees_manquantes"]

def test_simulateur_calcul():
    r = estimer_aides(B, echelon=3, loyer=450, zone=2, situation="seul")
    assert r["bourse_annuelle"] == 3828 and r["bourse_mensuelle"] == 382.8
    assert 230 <= r["aide_logement_mensuelle"] <= 250  # ordre de grandeur ~236 € (zone 2, loyer 450, sans ressources)

def test_chunk_et_html():
    html = "<main><h2>Âge</h2><p>" + "mot " * 500 + "</p></main>"
    secs = extract_sections(html)
    assert secs[0][0] == "Âge"
    assert len(chunk(secs[0][1], 200)) >= 1
