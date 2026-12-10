"""Thin client for a local Ollama server (generation only).

Embeddings live in ``embeddings.py``. This module raises a typed error when
Ollama is unreachable so callers can fall back to deterministic output. A
short-lived availability cache avoids repeatedly probing a dead server.
"""

import time

import requests
from django.conf import settings

_AVAILABILITY_TTL = 15.0
_availability = {"checked": False, "checked_at": 0.0, "available": False}


class AIServiceUnavailable(Exception):
    """Raised when the local model server cannot be reached or returns nothing."""


def is_enabled():
    return getattr(settings, "OLLAMA_ENABLED", True)


def server_available():
    """Whether Ollama is reachable, cached for a short window."""
    if not is_enabled():
        return False
    now = time.time()
    if (
        _availability["checked"]
        and now - _availability["checked_at"] < _AVAILABILITY_TTL
    ):
        return _availability["available"]
    try:
        requests.get(settings.OLLAMA_HOST.rstrip("/"), timeout=2)
        available = True
    except requests.exceptions.RequestException:
        available = False
    _availability.update(checked=True, checked_at=now, available=available)
    return available


class OllamaClient:
    def __init__(self, host=None, model=None):
        self.host = (host or settings.OLLAMA_HOST).rstrip("/")
        self.model = model or settings.OLLAMA_MODEL

    def _post(self, path, payload, timeout=120):
        try:
            response = requests.post(f"{self.host}{path}", json=payload, timeout=timeout)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as exc:
            raise AIServiceUnavailable(str(exc)) from exc

    def generate(self, prompt, system=None, model=None):
        if not server_available():
            raise AIServiceUnavailable("Ollama is not available")
        payload = {
            "model": model or self.model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.4},
        }
        if system:
            payload["system"] = system
        data = self._post("/api/generate", payload)
        text = (data.get("response") or "").strip()
        if not text:
            raise AIServiceUnavailable("Ollama returned an empty response")
        return text

    def chat(self, messages, model=None):
        if not server_available():
            raise AIServiceUnavailable("Ollama is not available")
        payload = {
            "model": model or self.model,
            "messages": messages,
            "stream": False,
        }
        data = self._post("/api/chat", payload)
        message = data.get("message") or {}
        text = (message.get("content") or "").strip()
        if not text:
            raise AIServiceUnavailable("Ollama returned an empty response")
        return text

    def is_available(self):
        return server_available()


client = OllamaClient()
