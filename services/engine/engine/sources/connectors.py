"""Connectors for the free official sources in the five target jurisdictions.

Status of each (Dec 2026):
  verified shape   = request/response format taken from the provider's docs
  unverified shape = best available information; confirm on first live call
None of these were called live from the prototype environment, because its
network blocks the hosts. See README for how to enable them.
"""
from __future__ import annotations

import html
import re
import urllib.parse

from ..models import Authority
from .base import LegalSource, SourceInfo

_TAG = re.compile(r"<[^>]+>")


def _clean(s: str | None, n: int = 600) -> str:
    return html.unescape(_TAG.sub("", s or "")).strip()[:n]


# ---------------------------------------------------------------- US ----

class CourtListener(LegalSource):
    """US federal and state case law. REST v4 search, token auth.
    Terms: free membership API may NOT power a revenue-positive product;
    a commercial agreement with Free Law Project is required for Judgingly."""
    info = SourceInfo(
        name="courtlistener", jurisdictions=("US",), kinds=("case",),
        needs_key="COURTLISTENER_TOKEN",
        commercial_use="Commercial agreement required (membership API is non-commercial only)",
        docs="https://www.courtlistener.com/help/api/rest/search/",
    )
    BASE = "https://www.courtlistener.com/api/rest/v4/search/"

    # US-XX state suffix -> CourtListener court ids are many per state; we
    # filter by jurisdiction loosely via the query and let ranking do the rest.
    def search(self, query, jurisdiction, limit=5):
        data = self._get_json(self.BASE, {"q": query, "type": "o", "order_by": "score desc"},
                              headers={"Authorization": f"Token {self.key}"})
        out = []
        for r in data.get("results", [])[:limit]:
            snippet = " ".join(o.get("snippet", "") for o in r.get("opinions", [])[:1])
            out.append(Authority(
                id="", source=self.info.name, jurisdiction=jurisdiction, kind="case",
                title=r.get("caseName") or "Untitled",
                citation="; ".join(r.get("citation") or []) or None,
                url="https://www.courtlistener.com" + r.get("absolute_url", ""),
                date=r.get("dateFiled"), court=r.get("court"), excerpt=_clean(snippet)))
        return out


class ECFR(LegalSource):
    """US federal regulations (Code of Federal Regulations). No key."""
    info = SourceInfo(
        name="ecfr", jurisdictions=("US",), kinds=("regulation",), needs_key=None,
        commercial_use="US government work, public domain",
        docs="https://www.ecfr.gov/developers/documentation/api/v1",
    )
    BASE = "https://www.ecfr.gov/api/search/v1/results"

    def search(self, query, jurisdiction, limit=5):
        if jurisdiction not in ("US", "US-FED") and "-" in jurisdiction:
            return []  # state disputes: federal regs only rarely relevant
        data = self._get_json(self.BASE, {"query": query, "per_page": limit})
        out = []
        for r in data.get("results", [])[:limit]:
            h = r.get("hierarchy", {})
            cite = f"{h.get('title')} CFR {h.get('section') or h.get('part')}"
            out.append(Authority(
                id="", source=self.info.name, jurisdiction="US", kind="regulation",
                title=_clean((r.get("headings") or {}).get("section")) or cite, citation=cite,
                url=f"https://www.ecfr.gov/current/title-{h.get('title')}/section-{h.get('section')}",
                date=r.get("starts_on"), excerpt=_clean(r.get("full_text_excerpt"))))
        return out


class GovInfoUSCode(LegalSource):
    """US Code via govinfo search (api.data.gov key). Unverified shape."""
    info = SourceInfo(
        name="govinfo", jurisdictions=("US",), kinds=("statute",), needs_key="GOVINFO_API_KEY",
        commercial_use="US government work, public domain",
        docs="https://api.govinfo.gov/docs/",
    )
    BASE = "https://api.govinfo.gov/search"

    def search(self, query, jurisdiction, limit=5):
        import json as _j
        body = _j.dumps({"query": f"collection:USCODE {query}", "pageSize": limit,
                         "offsetMark": "*", "sorts": [{"field": "score", "sortOrder": "DESC"}]}).encode()
        data = self._get_json(f"{self.BASE}?api_key={self.key}", data=body,
                              headers={"Content-Type": "application/json"})
        return [Authority(id="", source=self.info.name, jurisdiction="US", kind="statute",
                          title=r.get("title", ""), citation=r.get("granuleId") or r.get("packageId"),
                          url=r.get("resultLink"), date=r.get("dateIssued"))
                for r in data.get("results", [])[:limit]]


# ------------------------------------------------------------ Canada ----

class CanLII(LegalSource):
    """Canadian case law and legislation METADATA only (titles, citations,
    URLs, citator links). No full text and no official keyword search, so it
    is used to verify and enrich citations, not to discover them.
    Limits: 5,000 calls/day, 2/s, 1 concurrent. Key on request; free for research,
    commercial product use needs CanLII's agreement."""
    info = SourceInfo(
        name="canlii", jurisdictions=("CA",), kinds=("case", "statute"), needs_key="CANLII_API_KEY",
        commercial_use="Key on request; commercial use needs CanLII's agreement",
        docs="https://github.com/canlii/API_documentation",
    )
    BASE = "https://api.canlii.org/v1"
    min_interval_s = 0.6

    def search(self, query, jurisdiction, limit=5):
        # Only lookups of the form "<databaseId>/<caseId>", e.g. "csc-scc/2008scc9".
        m = re.fullmatch(r"\s*([a-z\-]+)/([0-9a-z]+)\s*", query)
        if not m:
            return []
        d = self._get_json(f"{self.BASE}/caseBrowse/en/{m[1]}/{m[2]}/", {"api_key": self.key})
        return [Authority(id="", source=self.info.name, jurisdiction=jurisdiction, kind="case",
                          title=d.get("title", ""), citation=d.get("citation"), url=d.get("url"),
                          date=d.get("decisionDate"), excerpt=", ".join(d.get("keywords", "").split("—")[:8]))]


# --------------------------------------------------------- Australia ----

class AUFederalRegister(LegalSource):
    """Commonwealth legislation from the Federal Register of Legislation API.
    No key; commercial reuse allowed (CC BY). Respect crawl-delay; heavy
    crawls outside 08:00-20:00 AEST. Search criteria syntax is unverified."""
    info = SourceInfo(
        name="au-frl", jurisdictions=("AU",), kinds=("statute", "regulation"), needs_key=None,
        commercial_use="Allowed under CC BY 4.0",
        docs="https://api.prod.legislation.gov.au/swagger/index.html",
    )
    BASE = "https://api.prod.legislation.gov.au/v1/titles/search"

    def _query(self, criteria: str, top: int) -> list[dict]:
        url = f"{self.BASE}(criteria='{urllib.parse.quote(criteria)}')"
        return self._get_json(url, {"$select": "id,name,collection", "$top": top}).get("value", [])

    def search(self, query, jurisdiction, limit=5):
        q = query.replace("'", " ").replace('"', " ").strip()
        rows = (self._query(f'and(text("{q}",name,contains),collection(Act),status(InForce))', 50)
                + self._query(f'and(text("{q}",nameAndText,contains),status(InForce))', limit * 3))
        seen, out = set(), []
        for r in rows:
            name = r.get("name", "")
            if r.get("id") in seen or re.search(r"\b(Amendment|Repeal|Extension|Appointment)\b", name):
                continue
            seen.add(r.get("id"))
            # Shortest titles first: principal Acts beat instruments made under them.
            out.append(r)
        out.sort(key=lambda r: (r.get("collection") != "Act", len(r.get("name", ""))))
        return [Authority(id="", source=self.info.name, jurisdiction="AU",
                          kind="statute" if r.get("collection") in ("Act", "Constitution") else "regulation",
                          title=r.get("name", ""), citation=r.get("id"),
                          url=f"https://www.legislation.gov.au/{r.get('id')}/latest/text")
                for r in out[:limit]]


# ------------------------------------------------------- New Zealand ----

class NZLegislation(LegalSource):
    """NZ Acts and secondary legislation. Key by email to PCO; 10,000/day.
    No copyright in NZ legislation."""
    info = SourceInfo(
        name="nz-legislation", jurisdictions=("NZ",), kinds=("statute", "regulation"),
        needs_key="NZ_LEGISLATION_API_KEY",
        commercial_use="Free to reuse; no copyright in NZ legislation",
        docs="https://api.legislation.govt.nz/docs/",
    )
    BASE = "https://api.legislation.govt.nz/v0/works/"

    def search(self, query, jurisdiction, limit=5):
        data = self._get_json(self.BASE, {"search_term": query, "search_field": "content",
                                          "legislation_status": "in_force", "per_page": limit},
                              headers={"X-Api-Key": self.key})
        out = []
        for r in data.get("results", [])[:limit]:
            v = r.get("latest_matching_version") or r
            out.append(Authority(id="", source=self.info.name, jurisdiction="NZ",
                                 kind="statute" if v.get("legislation_type") == "act" else "regulation",
                                 title=v.get("title", ""), citation=v.get("work_id"),
                                 url=f"https://www.legislation.govt.nz/{(v.get('work_id') or '').replace('_', '/')}"))
        return out


# ---------------------------------------------------------------- EU ----

class EURLexCellar(LegalSource):
    """EU legislation (CELEX sector 3) and CJEU case law (sector 6) through
    the Publications Office's public Cellar SPARQL endpoint. No key; EU
    documents are reusable under Commission Decision 2011/833/EU."""
    info = SourceInfo(
        name="eurlex", jurisdictions=("EU",), kinds=("statute", "regulation", "case"), needs_key=None,
        commercial_use="Reuse allowed with attribution (Decision 2011/833/EU)",
        docs="https://op.europa.eu/en/web/cellar",
    )
    BASE = "https://publications.europa.eu/webapi/rdf/sparql"

    QUERY = """PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
SELECT DISTINCT ?celex ?title ?date WHERE {
  ?work cdm:resource_legal_id_celex ?celex ;
        cdm:work_has_resource-type <http://publications.europa.eu/resource/authority/resource-type/%(rtype)s> .
  OPTIONAL { ?work cdm:work_date_document ?date }
  ?expr cdm:expression_belongs_to_work ?work ;
        cdm:expression_uses_language <http://publications.europa.eu/resource/authority/language/ENG> ;
        cdm:expression_title ?title .
  %(filters)s
} LIMIT %(limit)d"""
    TYPES = (("REG", "regulation"), ("DIR", "statute"), ("JUDG", "case"))

    def search(self, query, jurisdiction, limit=5):
        words = [w for w in re.findall(r"[A-Za-z]{4,}", query.lower())][:3]
        if not words:
            return []
        filters = "\n  ".join(f'FILTER(CONTAINS(LCASE(STR(?title)), "{w}"))' for w in words)
        out = []
        for rtype, kind in self.TYPES:
            q = self.QUERY % {"rtype": rtype, "filters": filters, "limit": limit}
            data = self._get_json(self.BASE, {"query": q, "format": "application/sparql-results+json"},
                                  headers={"Accept": "application/sparql-results+json"}, timeout=60)
            for b in data.get("results", {}).get("bindings", []):
                celex = b["celex"]["value"]
                out.append(Authority(id="", source=self.info.name, jurisdiction="EU", kind=kind,
                                     title=_clean(b["title"]["value"].replace("#", " — "), 300), citation=f"CELEX:{celex}",
                                     url=f"https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:{celex}",
                                     date=b.get("date", {}).get("value")))
        return out


# ------------------------------------------------ licence-only sources ----

LICENCE_ONLY = {
    "AustLII": "Australian case law. Blocks automated agents; republishing needs an agreement with AustLII.",
    "NZLII": "NZ case law. Same policy as AustLII.",
    "CanLII full text": "Canadian decision text is not in the API; needs a CanLII agreement.",
    "Westlaw / Lexis": "Headnotes and citators (is a case still good law). Paid licence.",
}

ALL_CONNECTORS = (CourtListener, ECFR, GovInfoUSCode, CanLII, AUFederalRegister, NZLegislation, EURLexCellar)
