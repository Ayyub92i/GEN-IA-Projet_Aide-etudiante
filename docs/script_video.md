# Vidéo 3–5 min — mêmes exemples pour chaque niveau
Exemples fixes : (A) « Quelles sont les conditions d'âge et de ressources pour une bourse ? » (B) « Boursier échelon 3, studio non meublé, quelles aides et quel montant ? » (C) « Quel jour exact ma bourse est-elle versée ce mois-ci ? »

1. Problème + protocole (45 cas, mêmes métriques).
2.  `python app.py --niveau 0..3` avec A, B, C : montrer hallucination (N0), citations + « je ne sais pas » (N1), simulateur + confirmation du résumé (N2), contrôle des citations (N3).
3.  Lecture commentée de `results/summary.md` : meilleurs gains, niveaux qui n'apportent rien, coût.
4.  Limites et conclusion.
Astuce : enregistrer chaque niveau dès qu'il fonctionne.
