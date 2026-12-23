"""OpenAI Chat Completions over urllib (no SDK), JSON mode, images as data URLs.

Config (quote-studio/.env or environment):
  OPENAI_API_KEY   required for the LLM; without it the chat runs on rules only
  OPENAI_MODEL     default gpt-4.1-mini (must support images and JSON mode)
  OPENAI_READ_MODEL default gpt-4.1: reads a brand's own files at /find/ (the smaller model picks wrong designs)
  OPENAI_BASE_URL  default https://api.openai.com/v1
  SSL_CERT_FILE    CA bundle; on macOS one is built from the keychain (office TLS interception)

Daily AI caps (budget.py): over a cap, available() is false and chat_json raises LLMError("ai_cap: ..."), so the
callers fall back to rules. Each call's latency and estimated cost go on the request context (track.py).
"""
import json
import os
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CERT = ROOT / "certs" / "ca.pem"


def load_env():
    p = ROOT / ".env"
    if p.exists():
        for line in p.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_env()


def key():
    return os.environ.get("OPENAI_API_KEY", "").strip()


def model():
    return os.environ.get("OPENAI_MODEL", "gpt-4.1-mini").strip()


def available():
    """A key is set and today's AI caps (visitor and global) are not reached."""
    if not key():
        return False
    try:
        import budget
        return budget.check() is None
    except ImportError:
        return True


INR_PER_USD = 88
PRICE_USD_PER_M = {"gpt-4.1-mini": (0.4, 1.6), "gpt-4o-mini": (0.15, 0.6), "gpt-4.1": (2.0, 8.0),
                   "gpt-4o": (2.5, 10.0)}                 # (input, output) per million tokens


def cost_inr(model_name, usage):
    pin, pout = PRICE_USD_PER_M.get(model_name, PRICE_USD_PER_M["gpt-4.1-mini"])
    pt, ct = (usage or {}).get("prompt_tokens") or 0, (usage or {}).get("completion_tokens") or 0
    return round((pt * pin + ct * pout) / 1e6 * INR_PER_USD, 4)


def _has_image(messages):
    for m in messages:
        c = m.get("content") if isinstance(m, dict) else None
        if isinstance(c, list) and any(isinstance(x, dict) and x.get("type") in ("image_url", "file") for x in c):
            return True
    return False


_ctx = None


def ssl_context():
    """Default trust store, plus the macOS keychain roots when the office network re-signs TLS."""
    global _ctx
    if _ctx:
        return _ctx
    cafile = os.environ.get("SSL_CERT_FILE")
    if not cafile and sys.platform == "darwin":
        if not CERT.exists():
            try:
                CERT.parent.mkdir(exist_ok=True)
                pem = subprocess.run(["security", "find-certificate", "-a", "-p",
                                      "/Library/Keychains/System.keychain",
                                      "/System/Library/Keychains/SystemRootCertificates.keychain"],
                                     capture_output=True, text=True, timeout=20).stdout
                if "BEGIN CERTIFICATE" in pem:
                    CERT.write_text(pem)
            except Exception:
                pass
        if CERT.exists():
            cafile = str(CERT)
    _ctx = ssl.create_default_context(cafile=cafile) if cafile else ssl.create_default_context()
    return _ctx


class LLMError(Exception):
    pass


LAST = {}                                          # the last call's model and token usage (vision.py logs it)


def chat_json(messages, max_tokens=600, timeout=60, temperature=None, use=None):
    """Send messages, return the parsed JSON object the model replies with. temperature: None = the model's default."""
    if not key():
        raise LLMError("no OPENAI_API_KEY")
    photo = _has_image(messages)
    try:
        import budget
        capped = budget.take(photo)
    except ImportError:
        capped = None
    if capped:
        raise LLMError(f"ai_cap: daily {capped} cap reached")
    t0 = time.time()
    base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    tried, last = [], ""
    for m in [use or model(), os.environ.get("OPENAI_FALLBACK_MODEL", "gpt-4o-mini")]:
        if m in tried:
            continue
        tried.append(m)
        body = {"model": m, "messages": messages, "response_format": {"type": "json_object"},
                "max_completion_tokens": max_tokens}
        if temperature is not None:
            body["temperature"] = temperature
        req = urllib.request.Request(base + "/chat/completions", data=json.dumps(body).encode(),
                                     headers={"Authorization": "Bearer " + key(),
                                              "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ssl_context()) as r:
                data = json.loads(r.read())
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:400]
            last = f"HTTP {e.code}: {detail}"
            if e.code == 404 or (e.code == 400 and "model" in detail.lower()):
                continue                       # unknown or unsuitable model: try the fallback
            raise LLMError(f"HTTP {e.code}: {detail}")
        except urllib.error.URLError as e:
            raise LLMError(f"network: {e.reason}")
        LAST.clear()
        LAST.update(model=m, usage=data.get("usage") or {})
        try:
            import track
            track.note_llm(m, int((time.time() - t0) * 1000), cost_inr(m, LAST["usage"]), photo)
        except ImportError:
            pass
        text = data["choices"][0]["message"].get("content") or "{}"
        try:
            return json.loads(text), m
        except json.JSONDecodeError:
            raise LLMError("model did not return JSON")
    raise LLMError("no usable model (tried " + ", ".join(tried) + "). " + last)
