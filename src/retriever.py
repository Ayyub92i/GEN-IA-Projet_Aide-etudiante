"""Retriever : BM25 + dense + fusion RRF (écrite à la main)."""
from .common import load_passages, tokenize
from .bm25 import BM25
from .dense import Dense


def rrf(rankings, k=60):
    """Reciprocal Rank Fusion : score(d) = somme 1/(k + rang)."""
    sc = {}
    for r in rankings:
        for rang, i in enumerate(r, 1):
            sc[i] = sc.get(i, 0.0) + 1.0 / (k + rang)
    return sorted(sc.items(), key=lambda x: -x[1])


class Retriever:
    def __init__(self, path="data/passages.jsonl", backend="auto"):
        self.p = load_passages(path)
        self.toks = [tokenize(f"{p['fiche']} {p['section']} {p['texte']}") for p in self.p]
        self.bm25 = BM25(self.toks)
        self.dense = Dense([f"{p['fiche']}. {p['section']}. {p['texte']}" for p in self.p], backend)

    def search(self, query, k=5, mode="hybrid", pool=20):
        pool = max(pool, k)
        bm = self.bm25.search(tokenize(query), pool)
        de = self.dense.search(query, pool)
        if mode == "bm25":
            ranked = bm
        elif mode == "dense":
            ranked = de
        else:
            ranked = rrf([[i for i, _ in bm], [i for i, _ in de]])
        return [dict(self.p[i], score=round(s, 4), rang=r) for r, (i, s) in enumerate(ranked[:k], 1)]

    def coverage(self, query, hits):
        """Part des mots de la question retrouvés dans le meilleur passage (aide à l'abstention)."""
        q = set(tokenize(query))
        if not q or not hits:
            return 0.0
        return max(len(q & set(tokenize(h["texte"] + " " + h["section"] + " " + h["fiche"]))) / len(q) for h in hits)
