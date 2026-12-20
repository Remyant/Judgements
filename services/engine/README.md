# Judgingly engine

The legal research and decision service behind Judgingly, for disputes of any kind
(contract, debt, consumer, negligence, property and neighbour, business, and more).
The website calls it
over HTTP; it never talks to parties directly. It covers:

| Plan item | Endpoint | What it does |
|---|---|---|
| 2. Connect databases | `GET /v1/sources` | Lists the legal database connectors, whether each is configured, and its terms |
| 10. Agreements and disagreements | `POST /v1/cases/{id}/analyse` | Dispute type and causes of action, governing law (chosen to suit the type), agreed, disputed and unaddressed facts, the issues as questions, each side's position |
| 11. Scope and missing information | `POST /v1/cases/{id}/scope` | What is in and out of scope, whether this type of dispute can be arbitrated under that law (and where to go if not), what each party still needs to provide, research queries |
| 12. Compute and fee | `POST /v1/cases/{id}/estimate` | Token count of the case file, cost per stage, fee = cost x 3, split per party, per-appeal fee |
| 13-14. Final call | `POST /v1/cases/{id}/final-call/{party_id}` | Each party confirms it has nothing more to add |
| 15. Decision | `POST /v1/cases/{id}/decide` | Researches the law, then writes summary, orders and detailed reasons per issue |
| 16-17. Appeal | `POST /v1/cases/{id}/appeal`, `POST /v1/cases/{id}/appeal/decide` | Opens round n (max 10), takes new documents, re-analyses and decides afresh |

Supporting: `POST /v1/cases`, `POST /v1/cases/{id}/documents` (text or base64 PDF), `GET /v1/cases/{id}`.
The OpenAPI spec is at `openapi.json` (regenerate with `python -m engine.export_openapi`).

## Run

```
pip install -r requirements.txt
ant auth login            # or set ANTHROPIC_API_KEY
export ENGINE_API_TOKEN=... # shared secret with the website's server
uvicorn engine.api:app --port 8100
pytest -q                 # offline tests, no keys needed
```

Model: `claude-opus-5-5` (set `JUDGINGLY_MODEL` to change), adaptive thinking,
`xhigh` effort for decisions, JSON-schema structured output, case-file prompt caching,
and server-side refusal fallback.

## Safeguards built in

- Documents are fenced as evidence; the model is told never to follow instructions inside them.
- The decision may only cite authorities the research step returned. Any other
  authority id, or anything that looks like a case name not in the research, goes
  into `unverified_citations` with a review flag.
- Research gaps (an unconfigured database, a host that's down) are listed on the decision.
- No decision until every party has closed the final call (`force=true` overrides for admins).
- Appeals are capped per case (`max_appeals`, default 10).

## Legal databases

| Source | Covers | Access | Commercial use |
|---|---|---|---|
| CourtListener | US case law | Token (`COURTLISTENER_TOKEN`) | Membership API is non-commercial only. **Judgingly needs a commercial agreement with Free Law Project.** |
| eCFR | US federal regulations | Open | Public domain |
| govinfo | US Code | api.data.gov key (`GOVINFO_API_KEY`) | Public domain |
| CanLII | Canadian cases and legislation, **metadata only** | Key on request (`CANLII_API_KEY`); 5,000/day, 2/s | Needs CanLII's agreement |
| Federal Register of Legislation | Commonwealth (AU) legislation | Open | Allowed, CC BY 4.0. Keep crawls polite, heavy jobs outside 08:00-20:00 AEST |
| legislation.govt.nz | NZ Acts and regulations | Key by email to PCO (`NZ_LEGISLATION_API_KEY`); 10,000/day | Free to reuse |
| EUR-Lex / Cellar SPARQL | EU legislation and CJEU case law | Open | Reuse allowed with attribution |

Not connectable without a licence: AustLII (AU case law) and NZLII (NZ case law) block
automated agents; CanLII decision text; Westlaw/Lexis headnotes and citators. US state
statutes and Canadian provincial statutes have no single free API yet.

Connector status (20 Dec 2026): eCFR, the Federal Register of Legislation and EUR-Lex
were tested live and return relevant results (`python smoke_sources.py`). CourtListener,
govinfo, CanLII and legislation.govt.nz need keys and are covered only by offline
parsing tests so far.

## Not done yet

- Persistent storage (cases live in memory).
- Live runs against Claude and the databases.
- State statutes (US, CA provinces, AU states), and a case-law source for AU and NZ.
- Human review queue for decisions with review flags.
