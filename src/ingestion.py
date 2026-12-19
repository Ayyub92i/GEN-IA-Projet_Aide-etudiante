"""Collecte -> nettoyage -> découpage en passages numérotés.
Usage : python -m src.ingestion --sources data/sources.csv --out data/passages.jsonl
        python -m src.ingestion --demo        (corpus fictif pour tester le code)
sources.csv : colonnes titre,url (titre vide = <h1> de la page). Fiches service-public.gouv.fr, licence Etalab 2.0 / Licence Ouverte."""
import argparse, csv, json, os, re, shutil, time, datetime
import requests
from bs4 import BeautifulSoup


def fetch(url, cache_dir="data/fiches_brutes"):
    os.makedirs(cache_dir, exist_ok=True)
    path = os.path.join(cache_dir, re.sub(r"\W+", "_", url)[-120:] + ".html")
    if not os.path.exists(path):
        r = requests.get(url, headers={"User-Agent": "projet-etudiant-ia-generative/1.0"}, timeout=30)
        r.raise_for_status()
        open(path, "w", encoding="utf-8").write(r.text)
        time.sleep(1)   # politesse envers le serveur
    return open(path, encoding="utf-8").read()


NOISE = ("Ajouter à mes favoris", "Ce sujet vous intéresse", "Vous avez une question ?", "Voir toutes les situations",
         "Je déménage en France", "Copier le lien", "Vous recevrez un courriel", "Vous serez alerté", "Ce sujet a été ajouté", "Vous avez noté", "Ajoutez cette page", "Pivot Local", "Quelle est votre ville", "Je fais une remarque",
         "Masquer le message", "caractères restants", "Votre adresse électronique", "Tout déplier", "Répondez aux questions")
STOP_TITLES = ("Cette page vous a-t-elle été utile", "Recevoir la lettre", "Suivez-nous")


def page_title(html):
    h1 = BeautifulSoup(html, "html.parser").find("h1")
    return re.sub(r"\s+", " ", h1.get_text(" ", strip=True)) if h1 else "Sans titre"


def extract_sections(html):
    """-> liste de (titre_section, [paragraphes]) en suivant h1/h2/h3/p/li du contenu principal."""
    soup = BeautifulSoup(html, "html.parser")
    for t in soup(["script", "style", "nav", "header", "footer", "aside", "form"]):
        t.decompose()
    root = soup.find("main") or soup.body or soup
    sections, title, paras = [], "Introduction", []
    for el in root.find_all(["h1", "h2", "h3", "p", "li"]):
        txt = re.sub(r"\s+", " ", el.get_text(" ", strip=True))
        txt = re.sub(r"\s*:?\s*titleContent", "", txt).strip()
        if not txt:
            continue
        if any(txt.startswith(t) for t in STOP_TITLES):
            break
        if any(n in txt for n in NOISE):
            continue
        if el.name in ("h1", "h2", "h3"):
            if paras:
                sections.append((title, paras))
            title, paras = txt, []
        elif len(txt.split()) >= 4:
            paras.append(txt)
    if paras:
        sections.append((title, paras))
    return sections


def chunk(paras, target=200, overlap=30):
    """Regroupe des paragraphes en passages d'environ `target` mots, avec léger chevauchement."""
    out, cur = [], []
    for p in paras:
        w = p.split()
        if cur and len(cur) + len(w) > target:
            out.append(" ".join(cur))
            cur = cur[-overlap:]
        cur += w
    if len(cur) > overlap or not out:
        out.append(" ".join(cur))
    return out


MIN_SECTION_MOTS = 120   # une section plus courte est fusionnée avec la précédente


def build(sources, out_path):
    from collections import Counter
    pages = []
    for row in sources:
        html = fetch(row["url"])
        row["titre"] = (row.get("titre") or "").strip() or page_title(html)   # titre vide -> <h1>
        pages.append((row, extract_sections(html)))
    # paragraphes présents dans >= 8 fiches = gabarit du site (menus, bandeaux) -> supprimés partout ;
    # paragraphes partagés par quelques fiches (ex. APL/ALF/ALS) = vrai contenu -> gardés dans la 1re fiche seulement
    cnt = Counter(p for _, secs in pages for p in {p for _, ps in secs for p in ps})
    passages, n, seen = [], 0, set()
    for row, secs in pages:
        merged = []
        for sec, paras in secs:
            keep = [p for p in paras if cnt[p] < 8 and p not in seen]
            seen.update(keep)
            if not keep:
                continue
            if merged and sum(len(x.split()) for x in merged[-1][1]) < MIN_SECTION_MOTS:
                merged[-1] = (merged[-1][0], merged[-1][1] + keep)
            else:
                merged.append((sec, keep))
        for sec, paras in merged:
            for txt in chunk(paras):
                n += 1
                passages.append({"id": f"P{n:03d}", "fiche": row["titre"], "section": sec, "url": row["url"],
                                 "texte": txt, "n_mots": len(txt.split()), "date_collecte": datetime.date.today().isoformat()})
    with open(out_path, "w", encoding="utf-8") as f:
        for p in passages:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    words = sum(p["n_mots"] for p in passages)
    print(f"{len(passages)} passages, {words} mots -> {out_path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sources", default="data/sources.csv")
    ap.add_argument("--out", default="data/passages.jsonl")
    ap.add_argument("--demo", action="store_true")
    a = ap.parse_args()
    if a.demo:
        shutil.copy("data/demo_passages.jsonl", a.out)
        print("Corpus DÉMO (fictif) copié vers", a.out)
    else:
        build(list(csv.DictReader(open(a.sources, encoding="utf-8"))), a.out)