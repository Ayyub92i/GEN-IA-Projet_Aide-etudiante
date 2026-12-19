import json, collections
P = [json.loads(l) for l in open("data/passages.jsonl", encoding="utf-8")]
by = collections.defaultdict(list)
for p in P: by[p["fiche"]].append(p["n_mots"])
print("Passages par fiche (nb passages / mots) :")
for f, w in by.items(): print(f"  {len(w):3d} / {sum(w):5d}  {f[:70]}")
n = sorted(p["n_mots"] for p in P)
print("\nlongueur min / médiane / max :", n[0], n[len(n)//2], n[-1])
print("passages < 40 mots :", sum(x < 40 for x in n))
d = collections.Counter(p["texte"][:80] for p in P)
print("\nDébuts de passage répétés (possible texte parasite) :")
for t, c in d.most_common(5):
    if c > 1: print(f"  x{c}  {t}")
print("\n3 passages au hasard :")
import random
for p in random.sample(P, 3): print(f"\n[{p['id']}] {p['fiche']} – {p['section']}\n{p['texte'][:300]}")