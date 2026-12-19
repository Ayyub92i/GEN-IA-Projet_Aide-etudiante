"""BM25 et TF-IDF écrits sans framework (composant 'fait main' du projet)."""
import math
from collections import Counter, defaultdict


class BM25:
    def __init__(self, docs_tokens, k1=1.5, b=0.75):
        self.k1, self.b = k1, b
        self.N = len(docs_tokens)
        self.dl = [len(d) for d in docs_tokens]
        self.avgdl = sum(self.dl) / max(1, self.N)
        self.index = defaultdict(list)           # terme -> [(doc, fréquence)]
        for i, d in enumerate(docs_tokens):
            for t, f in Counter(d).items():
                self.index[t].append((i, f))

    def idf(self, t):
        n = len(self.index.get(t, ()))
        return math.log((self.N - n + 0.5) / (n + 0.5) + 1)

    def scores(self, q_tokens):
        sc = defaultdict(float)
        for t in set(q_tokens):
            idf = self.idf(t)
            for i, f in self.index.get(t, ()):
                den = f + self.k1 * (1 - self.b + self.b * self.dl[i] / self.avgdl)
                sc[i] += idf * f * (self.k1 + 1) / den
        return sc

    def search(self, q_tokens, k=10):
        sc = self.scores(q_tokens)
        return sorted(sc.items(), key=lambda x: -x[1])[:k]


class TfIdf:
    """Version simple (cosinus sur vecteurs tf-idf) pour comparer avec BM25."""
    def __init__(self, docs_tokens):
        self.N = len(docs_tokens)
        df = Counter(t for d in docs_tokens for t in set(d))
        self.idf = {t: math.log(self.N / n) + 1 for t, n in df.items()}
        self.vecs = [self._vec(d) for d in docs_tokens]

    def _vec(self, toks):
        c = Counter(toks)
        v = {t: (1 + math.log(f)) * self.idf.get(t, 0) for t, f in c.items()}
        n = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {t: x / n for t, x in v.items()}

    def search(self, q_tokens, k=10):
        q = self._vec(q_tokens)
        res = [(i, sum(w * d.get(t, 0) for t, w in q.items())) for i, d in enumerate(self.vecs)]
        return sorted([r for r in res if r[1] > 0], key=lambda x: -x[1])[:k]
