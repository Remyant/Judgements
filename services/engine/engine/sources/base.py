"""Common interface for every legal database connector."""
from __future__ import annotations

import json
import os
import time
import urllib.parse
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import dataclass

from ..models import Authority


class SourceUnavailable(RuntimeError):
    """Raised when a connector has no credentials or its host cannot be reached."""


@dataclass
class SourceInfo:
    name: str
    jurisdictions: tuple[str, ...]      # top-level codes it covers, e.g. ("US",)
    kinds: tuple[str, ...]              # "case", "statute", "regulation"
    needs_key: str | None               # env var holding the key, if any
    commercial_use: str                 # one line on what the terms allow
    docs: str


class LegalSource(ABC):
    info: SourceInfo
    min_interval_s: float = 0.5          # polite default; CanLII needs >= 0.5

    def __init__(self) -> None:
        self._last_call = 0.0

    @property
    def key(self) -> str | None:
        return os.environ.get(self.info.needs_key) if self.info.needs_key else None

    def available(self) -> bool:
        return self.info.needs_key is None or bool(self.key)

    def covers(self, jurisdiction: str) -> bool:
        return jurisdiction.split("-")[0] in self.info.jurisdictions

    @abstractmethod
    def search(self, query: str, jurisdiction: str, limit: int = 5) -> list[Authority]:
        """Return authorities with ids left blank; the research step numbers them."""

    # --- HTTP helper (stdlib only, so the engine has no HTTP dependency) ---
    def _get_json(self, url: str, params: dict | None = None, headers: dict | None = None,
                  data: bytes | None = None, timeout: float = 20) -> dict:
        if not self.available():
            raise SourceUnavailable(f"{self.info.name}: set {self.info.needs_key}")
        wait = self.min_interval_s - (time.monotonic() - self._last_call)
        if wait > 0:
            time.sleep(wait)
        if params:
            url = f"{url}{'&' if '?' in url else '?'}{urllib.parse.urlencode(params, doseq=True)}"
        req = urllib.request.Request(url, data=data, headers={"Accept": "application/json",
                                                              "User-Agent": "judgingly-engine/0.1",
                                                              **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                self._last_call = time.monotonic()
                return json.loads(resp.read().decode("utf-8"))
        except OSError as e:  # URLError, HTTPError, timeouts
            raise SourceUnavailable(f"{self.info.name}: {e}") from e
