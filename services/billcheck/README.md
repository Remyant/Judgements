# Judgingly lawyer bill checker

Helps a client find out whether their lawyer's bill is fair. The client describes the
matter and what they agreed with the firm (rates, billing unit, estimate), uploads the
invoices, and gets a private report of **possible discrepancies**, with an estimate of
what a fair bill would be, the formal routes to challenge it in their region, and a
polite letter to send the firm.

Same conventions as `services/engine`: Python, FastAPI, Claude structured outputs,
bearer-token auth from the website's server. It is a separate service so it can ship
on its own.

## API

| Endpoint | What it does |
|---|---|
| `POST /v1/billchecks` | Start a bill check: client, matter (type, jurisdiction, what the lawyer was engaged to do, amount at stake, outcome, urgency) and engagement (timekeepers and agreed rates, billing unit, estimate, fixed fee, dates, costs agreement text) |
| `POST /v1/billchecks/{id}/invoices` | Add a bill as structured `entries`, a `csv` export, a `ledes` 1998B file, or free `text` / `pdf_base64` (read by Claude, figures copied not computed) |
| `PATCH /v1/billchecks/{id}/entries/{entry_id}` | Client redacts a privileged narrative, or corrects a transcription |
| `POST /v1/billchecks/{id}/estimate` | Fee quote for the AI review: compute cost x 3, USD 5 floor |
| `POST /v1/billchecks/{id}/review` | `{"mode": "rules"}` (free, no AI) or `{"mode": "ai"}` (full review). Returns the report |
| `GET /v1/billchecks/{id}/report` | Latest report (or `?report_id=`) |
| `POST /v1/billchecks/{id}/report/release` | A costs lawyer releases the report to the client |
| `GET /v1/billchecks/{id}/letter` | Plain-text letter to the firm asking about the main items |
| `GET /v1/remedies/{jurisdiction}` | How to challenge a bill there, with deadlines |

OpenAPI spec: `openapi.json` (regenerate with `python -m billcheck.export_openapi`).

## What it checks

**Rules (no AI, every review):** arithmetic (hours x rate, invoice totals); rates above the
agreed rate and unannounced rate rises; exact and near duplicates, within and across
invoices; two lawyers billing the same meeting, call or hearing; both sides of an internal
conference billed; block billing; time not in the agreed unit, 15-minute minimums, long
charges for short emails and calls, whole-and-half-hour rounding patterns; more than 12 (or
24) hours in a day; clerical work and the firm's own billing charged as legal work; filing
and service at a lawyer's rate; vague narratives; reading in after staff changes; office
overhead charged as a disbursement; work outside the engagement or invoice period; bills
over the estimate or fixed fee.

**AI review (mode `ai`):** Claude rates the matter's complexity 1-5, scores the bill against
the recognised fair-fee factors (time, skill, complexity, urgency, importance and amount at
stake, experience, any estimate, market rate, results), says what staffing was reasonable,
gives reasonable hours per phase and for the matter, then reviews every time entry for a
reasonable-hours range, the right seniority, and concerns (excessive time, unnecessary work,
senior rate for junior work, duplicates, out of scope).

**Report money.** Per entry, the report splits the bill into a *likely overcharge* (wrong on
the face of the bill: duplicates, arithmetic, rate above agreement, overhead) and *queried*
(the firm should justify it). It takes the largest amount any one finding puts on an entry,
so nothing is counted twice. The fair range is billed minus likely overcharge, down to
billed minus likely overcharge minus everything queried. All figures come from the bill and
arithmetic; the AI supplies judgements, never totals.

## Safeguards (from the legal review)

- Wording is "possible discrepancy" and "question for the firm", never fraud or dishonesty
  (a test enforces this).
- Reports start as `awaiting_costs_lawyer`; the website shows a report to the client only
  once it is `released`. Set `BILLCHECK_REQUIRE_REVIEW=0` to start them as `draft`.
- Clients can redact privileged narratives; redacted entries get numeric checks only.
- Bill text is fenced and the model is told never to follow instructions inside it.
- The website must show a privilege warning before upload and only let the client (or
  someone they authorise) upload. Reports are private to the client.

## Regions covered by `/v1/remedies`

AU-NSW, AU-VIC, AU-WA (Legal Profession Uniform Law: s 172 fair and reasonable, itemised bill
s 187, 60-day regulator costs dispute, 12-month costs assessment s 198, firm pays assessment
costs if cut by 15% or more s 204), AU-QLD, other AU, NZ (rule 9.1 factors; NZLS Standards
Committee, bills over NZD 2,000 and under two years old), CA-ON (Solicitors Act: 30 days as of
right, 12 months with leave, Cohen v Kealey factors, one-sixth rule), CA-BC, other CA, US (ABA
Model Rule 1.5, Formal Op. 93-379, state fee arbitration incl. California MFAA), EU (CCBE Code
3.4, Unfair Terms Directive and CJEU C-395/21 on hourly fees without an estimate, national fee
bodies). Each carries a note that a costs lawyer must confirm it before launch.

## Run

```
pip install -r requirements.txt
export ENGINE_API_TOKEN=...      # shared with the website's server
uvicorn billcheck.api:app --port 8200
pytest -q                        # offline, no keys needed
```

Try it without AI: post `examples/sample_billcheck.json`, then `examples/sample_bill.csv` as
`{"csv": ...}`, then review with `{"mode": "rules"}`. `examples/sample_report.json` shows the result.

## Not done yet

- Calibrate the starting time ranges in `billcheck/benchmarks.py` against real assessed
  bills and court scales (for example the NZ High Court Rules Schedule 3 time allocations).
  They are a heuristic, not a published scale.
- Persistent storage, and the costs-lawyer review queue on the website.
- Cross-matter checks (the same hours billed to two clients) need data from many bills.
- A live run against Claude (no API key in the build environment yet).
