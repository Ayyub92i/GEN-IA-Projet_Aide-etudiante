"""Outils communs : normalisation, tokenisation, chargement, JSON, contexte."""
import json, re, unicodedata
from dataclasses import dataclass, field
from typing import Callable

_STOP = ("le la les un une des de du d l et en à a au aux pour par sur dans que qui quoi ce ces se sa son ses "
         "est sont être avoir ai as avons ont je tu il elle nous vous ils elles mon ma mes ton ta tes leur leurs "
         "ne pas plus ou où mais donc or ni car si y quel quelle quels quelles comment combien quand puis peut "
         "faut dois c qu s n j m t suis es sommes").split()


def norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


STOP = {norm(w) for w in _STOP}


def stem(t: str) -> str:
    """Racinisation très légère : retire le pluriel."""
    return t[:-1] if len(t) > 4 and t[-1] in "sx" else t


def tokenize(text: str, stop: bool = True) -> list:
    out = []
    for t in re.findall(r"[a-z0-9]+", norm(text)):
        if stop and t in STOP:
            continue
        if len(t) < 2 and not t.isdigit():
            continue
        out.append(stem(t))
    return out


def load_passages(path: str) -> list:
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def extract_json(text: str):
    """Extrait le premier objet JSON d'un texte (le LLM ajoute parfois du texte autour)."""
    if not text:
        return None
    a, b = text.find("{"), text.rfind("}")
    if a == -1 or b <= a:
        return None
    try:
        return json.loads(text[a:b + 1])
    except json.JSONDecodeError:
        return None


@dataclass
class Context:
    llm: object
    retriever: object
    baremes: dict
    confirm: Callable = field(default=lambda resume: False)  # refus par défaut (sécurité)
    memoire_path: str = "memoire/resumes.jsonl"
