"""Garde les résultats d'avant correction du niveau 3 sous les étiquettes 3_v1 et 3:verify_v1 (à lancer UNE fois, avant de relancer 3 et 3:verify)."""
import csv, shutil
shutil.copy("results.csv", "results_avant_correction.csv")
R = list(csv.DictReader(open("results.csv", encoding="utf-8")))
for r in R:
    if r["level"] in ("3", "3:verify"):
        r["level"] += "_v1"
with open("results.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, list(R[0].keys())); w.writeheader(); w.writerows(R)
print("niveaux :", sorted({r["level"] for r in R}))