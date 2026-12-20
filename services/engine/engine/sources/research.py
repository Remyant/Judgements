"""Item 2: route research queries to the right databases and collect authorities."""
from __future__ import annotations

import logging

from ..models import Authority
from .base import LegalSource, SourceUnavailable
from .connectors import ALL_CONNECTORS

log = logging.getLogger(__name__)


class Researcher:
    def __init__(self, sources: list[LegalSource] | None = None, per_query: int = 5):
        self.sources = sources if sources is not None else [c() for c in ALL_CONNECTORS]
        self.per_query = per_query

    def status(self) -> list[dict]:
        return [{"name": s.info.name, "jurisdictions": s.info.jurisdictions, "kinds": s.info.kinds,
                 "configured": s.available(), "needs_key": s.info.needs_key,
                 "commercial_use": s.info.commercial_use, "docs": s.info.docs} for s in self.sources]

    def run(self, queries: list[dict[str, str]]) -> tuple[list[Authority], list[str]]:
        """queries: [{jurisdiction, query, purpose}]. Returns (authorities, gaps)."""
        found: dict[tuple, Authority] = {}
        gaps: list[str] = []
        for q in queries:
            jur = q.get("jurisdiction", "")
            srcs = [s for s in self.sources if s.covers(jur) and s.available()]
            if not srcs:
                gaps.append(f"No configured source for {jur}: '{q.get('query')}'")
                continue
            for s in srcs:
                try:
                    for a in s.search(q["query"], jur, self.per_query):
                        found.setdefault((a.source, a.citation or a.title), a)
                except SourceUnavailable as e:
                    gaps.append(str(e))
                    log.warning("%s", e)
        auths = list(found.values())
        for i, a in enumerate(auths, 1):
            a.id = f"A{i}"
        return auths, sorted(set(gaps))
