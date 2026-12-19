"""Recherche sémantique. Backend 'st' (sentence-transformers, multilingue) si dispo,
sinon 'hash' : embeddings hachés (mots + trigrammes de caractères), sans téléchargement.
Le backend utilisé est affiché et doit être déclaré dans le rapport."""
import os, zlib
import numpy as np
from .common import tokenize

ST_MODEL = os.getenv("EMB_MODEL", "intfloat/multilingual-e5-small")


def hash_embed(texts, dim=1024):
    M = np.zeros((len(texts), dim), dtype="float32")
    for i, t in enumerate(texts):
        for w in tokenize(t):
            feats = [(w, 2.0)] + [(f"<{w}>"[j:j + 3], 1.0) for j in range(max(1, len(w) - 1))]
            for f, wt in feats:
                h = zlib.crc32(f.encode())
                M[i, h % dim] += wt if (h >> 20) & 1 else -wt
    n = np.linalg.norm(M, axis=1, keepdims=True)
    return M / np.where(n == 0, 1, n)


class Dense:
    def __init__(self, texts, backend="auto", cache="data/emb_cache.npy"):
        self.backend, self.model = "hash", None
        if backend in ("auto", "st"):
            try:
                from sentence_transformers import SentenceTransformer
                self.model = SentenceTransformer(ST_MODEL)
                self.backend = "st"
            except Exception as e:
                if backend == "st":
                    raise
                print(f"[dense] sentence-transformers indisponible ({type(e).__name__}) -> backend 'hash'")
        cache = cache.replace(".npy", f"_{self.backend}.npy")
        if os.path.exists(cache) and np.load(cache).shape[0] == len(texts):
            self.D = np.load(cache)
        else:
            self.D = self._enc(["passage: " + t for t in texts]) if self.backend == "st" else hash_embed(texts)
            os.makedirs(os.path.dirname(cache) or ".", exist_ok=True)
            np.save(cache, self.D)

    def _enc(self, x):
        return np.asarray(self.model.encode(x, normalize_embeddings=True, show_progress_bar=False), dtype="float32")

    def search(self, query, k=10):
        q = self._enc(["query: " + query])[0] if self.backend == "st" else hash_embed([query])[0]
        s = self.D @ q
        idx = np.argsort(-s)[:k]
        return [(int(i), float(s[i])) for i in idx]
