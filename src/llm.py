"""Client LLM unique pour tous les niveaux (même modèle, même prompt de base).
Variables d'environnement : ANTHROPIC_API_KEY, LLM_MODEL (défaut claude-haiku-5-5), LLM_MOCK=1.
Sans clé API -> mode MOCK (réponses factices) : sert uniquement à tester le code, jamais à mesurer."""
import os, re, time, json
from dataclasses import dataclass


def _load_dotenv(path=".env"):
    """Charge les variables du fichier .env (jamais versionné) sans dépendance externe."""
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()


@dataclass
class Resp:
    text: str
    tin: int
    tout: int
    latency: float


class LLM:
    """Fournisseurs : 'anthropic' (ANTHROPIC_API_KEY), 'openai' = toute API compatible OpenAI
    (Groq, Gemini, Mistral, OpenRouter, Ollama local...) via LLM_BASE_URL / LLM_API_KEY, ou 'mock'.
    Variables : LLM_MODEL, LLM_BASE_URL, LLM_API_KEY, LLM_MIN_INTERVAL (secondes entre 2 appels, pour les quotas gratuits)."""
    def __init__(self, mock=None, model=None):
        self.provider = "mock"
        if mock is None and os.getenv("LLM_MOCK") != "1":
            if os.getenv("LLM_BASE_URL"):
                self.provider = "openai"
            elif os.getenv("ANTHROPIC_API_KEY"):
                self.provider = "anthropic"
        elif mock is False:
            self.provider = "openai" if os.getenv("LLM_BASE_URL") else "anthropic"
        self.mock = self.provider == "mock"
        default = "claude-haiku-5-5" if self.provider == "anthropic" else "llama-3.3-70b-versatile"
        self.model = model or os.getenv("LLM_MODEL", default)
        self.min_interval = float(os.getenv("LLM_MIN_INTERVAL", "0"))
        self._last = 0.0
        self.tin = self.tout = self.calls = self.retries = 0
        self.lat = 0.0
        if self.provider == "anthropic":
            import anthropic
            self.anthropic = anthropic
            self.client = anthropic.Anthropic()

    @property
    def name(self):
        return "MOCK" if self.mock else f"{self.provider}:{self.model}"

    def _throttle(self):
        wait = self._last + self.min_interval - time.time()
        if wait > 0:
            time.sleep(wait)

    def _call_openai(self, system, messages, max_tokens, temperature):
        import requests
        base = os.environ["LLM_BASE_URL"].rstrip("/")
        hdr = {"Content-Type": "application/json"}
        if os.getenv("LLM_API_KEY"):
            hdr["Authorization"] = "Bearer " + os.environ["LLM_API_KEY"]
        max_tokens = max(max_tokens, int(os.getenv("LLM_MIN_TOKENS", "0")))   # modèles à raisonnement : le raisonnement consomme le budget
        tok_key, send_temp = getattr(self, "_tok_key", "max_tokens"), getattr(self, "_send_temp", True)
        for attempt in range(10):
            payload = {"model": self.model, "messages": [{"role": "system", "content": system}] + messages, tok_key: max_tokens}
            if send_temp:
                payload["temperature"] = temperature
            self._throttle()
            t0 = time.time()
            r = requests.post(base + "/chat/completions", json=payload, headers=hdr, timeout=600)
            self._last = time.time()
            if r.status_code == 400:                      # certains modèles récents refusent max_tokens ou temperature
                msg = r.text
                if tok_key == "max_tokens" and "max_completion_tokens" in msg:
                    tok_key = self._tok_key = "max_completion_tokens"; continue
                if send_temp and "temperature" in msg:
                    send_temp = self._send_temp = False; continue
            if r.status_code in (429, 500, 502, 503, 504):      # quota atteint ou serveur occupé : on attend
                self.retries += 1
                wait = float(r.headers.get("retry-after", 0) or 0) or min(90, 4 * 2 ** attempt)
                print(f"[llm] HTTP {r.status_code}, nouvelle tentative dans {wait:.0f}s")
                time.sleep(wait)
                continue
            if r.status_code >= 400:
                raise RuntimeError(f"Erreur API {r.status_code}: {r.text[:300]}")
            d = r.json()
            u = d.get("usage") or {}
            text = (d["choices"][0]["message"].get("content") or "")
            return text, u.get("prompt_tokens"), u.get("completion_tokens"), time.time() - t0
        raise RuntimeError("API indisponible après 10 tentatives (quota atteint ?)")

    def complete(self, system, messages, max_tokens=900, temperature=0.0) -> Resp:
        t0 = time.time()
        if self.mock:
            text = mock_reply(system, messages)
            tin = len(system.split()) + sum(len(m["content"].split()) for m in messages)
            tout = len(text.split())
            dt = time.time() - t0
        elif self.provider == "openai":
            text, tin, tout, dt = self._call_openai(system, messages, max_tokens, temperature)
            tin = tin if tin is not None else len((system + " ".join(m["content"] for m in messages)).split())
            tout = tout if tout is not None else len(text.split())
        else:
            kw = dict(model=self.model, max_tokens=max_tokens, system=system, messages=messages)
            try:
                r = self.client.messages.create(temperature=temperature, **kw)
            except self.anthropic.BadRequestError:
                r = self.client.messages.create(**kw)
            text = "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
            tin, tout = r.usage.input_tokens, r.usage.output_tokens
            dt = time.time() - t0
        self.tin += tin; self.tout += tout; self.calls += 1; self.lat += dt
        return Resp(text, tin, tout, dt)

    def snapshot(self):
        return (self.tin, self.tout, self.calls, self.lat)   # latence = temps des requêtes réussies (hors attentes de quota)


# ---------- MOCK (tests hors ligne uniquement) ----------
def mock_reply(system, messages):
    last = messages[-1]["content"]
    if "#MODE:RAG" in system or "#MODE:REGEN" in system:
        m = re.search(r"\[(P\d+)\][^\n]*\n?([^\n]*)", last)
        if not m:
            return json.dumps({"statut": "inconnu", "texte": "[MOCK] Je ne sais pas.", "citations": []})
        return json.dumps({"statut": "reponse", "texte": f"[MOCK] {m.group(2)[:150]} [{m.group(1)}]", "citations": [m.group(1)]})
    if "#MODE:AGENT" in system:
        obs = [m["content"] for m in messages if m["content"].startswith("OBSERVATION")]
        if not obs:
            return json.dumps({"action": "outil", "outil": "rechercher_fiches", "args": {"requete": messages[0]["content"]}})
        ids = re.findall(r'"id": "(P\d+)"', obs[0])
        if ids:
            return json.dumps({"action": "final", "statut": "reponse", "texte": f"[MOCK] voir {ids[0]}", "citations": [ids[0]]})
        return json.dumps({"action": "final", "statut": "inconnu", "texte": "[MOCK] Je ne sais pas.", "citations": []})
    if "#MODE:RERANK" in system:
        ids = re.findall(r"\[(P\d+)\]", last)
        return json.dumps({"scores": {i: 1 for i in ids}})
    if "#MODE:VERIF" in system:
        return json.dumps({"ok": True, "problemes": []})
    return "[MOCK] Réponse du modèle seul (sans documents)."