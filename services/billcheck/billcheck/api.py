"""HTTP interface for the lawyer bill checker. Run: uvicorn billcheck.api:app --port 8200

Same conventions as services/engine: the website's server calls it with
`Authorization: Bearer $ENGINE_API_TOKEN`; browsers never call it directly.
Storage is in memory for the prototype.

Privacy rules the website must keep (from the legal review):
- Only the client, or someone they authorise, may create a bill check or upload.
- Show a privilege warning before upload; the client may redact narratives
  (send `redacted: true`, or PATCH an entry later).
- Reports are private to the client. Show a report to the client only once its
  status is `released` (a costs lawyer releases it when BILLCHECK_REQUIRE_REVIEW=1).
"""
from __future__ import annotations

import os
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from . import pipeline
from .jurisdictions import remedy_for
from .llm import LLM, ClaudeLLM
from .models import BillCheck, Engagement, Entry, Invoice, Matter, Remedy, Report
from .parse import parse_csv, parse_ledes

app = FastAPI(title="Judgingly bill checker", version="0.1.0",
              description="Checks a lawyer's bill against the matter's complexity and reasonable time, "
                          "and reports possible discrepancies.")


class Store:
    def __init__(self):
        self.items: dict[str, BillCheck] = {}

    def get(self, bc_id: str) -> BillCheck:
        if bc_id not in self.items:
            raise HTTPException(404, "Bill check not found")
        return self.items[bc_id]


STORE = Store()
_state: dict = {}


def get_llm() -> LLM:
    if "llm" not in _state:
        _state["llm"] = ClaudeLLM()
    return _state["llm"]


def auth(authorization: str | None = Header(default=None)):
    token = os.environ.get("ENGINE_API_TOKEN")
    if token and authorization != f"Bearer {token}":
        raise HTTPException(401, "Bad or missing engine token")


r = dict(dependencies=[Depends(auth)])


# ------------------------------------------------------------ bodies ----

class BillCheckIn(BaseModel):
    client_name: str
    matter: Matter
    engagement: Engagement = Engagement()


class EntryIn(BaseModel):
    date: str | None = None
    timekeeper: str = ""
    role: str | None = None
    description: str = ""
    kind: Literal["time", "disbursement", "fixed"] = "time"
    hours: float | None = None
    rate: float | None = None
    amount: float | None = None
    task_code: str | None = None
    redacted: bool = False


class InvoiceIn(BaseModel):
    """Give exactly one of entries, csv, ledes, text or pdf_base64."""
    number: str | None = None
    issued_on: str | None = None
    period_start: str | None = None
    period_end: str | None = None
    stated_subtotal: float | None = None
    stated_tax: float | None = None
    stated_total: float | None = None
    entries: list[EntryIn] | None = None
    csv: str | None = None
    ledes: str | None = None
    text: str | None = None
    pdf_base64: str | None = None
    pages: int | None = None


class EntryPatch(BaseModel):
    redacted: bool | None = None
    description: str | None = None


class ReviewIn(BaseModel):
    mode: Literal["rules", "ai"] = "ai"


class ReleaseIn(BaseModel):
    reviewer: str
    note: str | None = None


# ------------------------------------------------------------ routes ----

@app.post("/v1/billchecks", status_code=201, **r)
def create(body: BillCheckIn) -> BillCheck:
    bc = BillCheck(client_name=body.client_name, matter=body.matter, engagement=body.engagement)
    STORE.items[bc.id] = bc
    return bc


@app.get("/v1/billchecks/{bc_id}", **r)
def get(bc_id: str) -> BillCheck:
    return STORE.get(bc_id)


@app.post("/v1/billchecks/{bc_id}/invoices", status_code=201, **r)
def add_invoice(bc_id: str, body: InvoiceIn, llm: LLM = Depends(get_llm)) -> Invoice:
    from .parse import parse_date, role_of
    bc = STORE.get(bc_id)
    given = [k for k in ("entries", "csv", "ledes", "text", "pdf_base64") if getattr(body, k)]
    if len(given) != 1:
        raise HTTPException(422, "Give exactly one of entries, csv, ledes, text or pdf_base64")
    start, jur = bc.next_entry_id(), bc.matter.jurisdiction
    dfirst = not jur.upper().startswith("US")
    try:
        if body.entries:
            inv = Invoice(source_format="entries")
            for i, e in enumerate(body.entries):
                amount = e.amount if e.amount is not None else round((e.hours or 0) * (e.rate or 0), 2)
                inv.entries.append(Entry(id=f"E{start + i}", invoice_id=inv.id, date=parse_date(e.date, dfirst),
                                         timekeeper=e.timekeeper, role=role_of(e.role), description=e.description,
                                         kind=e.kind, hours=e.hours, rate=e.rate, amount=amount,
                                         task_code=e.task_code, redacted=e.redacted))
        elif body.csv:
            inv = parse_csv(body.csv, start, jur, bc.engagement.billing_increment_minutes)
        elif body.ledes:
            inv = parse_ledes(body.ledes, start)
        else:
            inv = pipeline.extract_invoice(bc, llm, text=body.text, pdf_base64=body.pdf_base64)
    except ValueError as e:
        raise HTTPException(422, str(e))
    for k in ("number", "stated_subtotal", "stated_tax", "stated_total"):
        if getattr(body, k) is not None:
            setattr(inv, k, getattr(body, k))
    for k in ("issued_on", "period_start", "period_end"):
        if getattr(body, k):
            setattr(inv, k, parse_date(getattr(body, k), dfirst))
    bc.invoices.append(inv)
    return inv


@app.patch("/v1/billchecks/{bc_id}/entries/{entry_id}", **r)
def patch_entry(bc_id: str, entry_id: str, body: EntryPatch) -> Entry:
    """Let the client redact a narrative (privilege) or correct a transcription."""
    bc = STORE.get(bc_id)
    e = next((e for e in bc.all_entries() if e.id == entry_id), None)
    if not e:
        raise HTTPException(404, "Entry not found")
    if body.redacted is not None:
        e.redacted = body.redacted
        if body.redacted:
            e.description = ""
    if body.description is not None and not e.redacted:
        e.description = body.description
    return e


@app.post("/v1/billchecks/{bc_id}/estimate", **r)
def estimate(bc_id: str, pdf_pages: int = 0):
    return pipeline.estimate(STORE.get(bc_id), pdf_pages)


@app.post("/v1/billchecks/{bc_id}/review", **r)
def review(bc_id: str, body: ReviewIn | None = None, llm: LLM = Depends(get_llm)) -> Report:
    bc = STORE.get(bc_id)
    body = body or ReviewIn()
    try:
        rep = pipeline.review(bc, llm if body.mode == "ai" else None)
    except ValueError as e:
        raise HTTPException(409, str(e))
    bc.reports.append(rep)
    return rep


def _report(bc: BillCheck, report_id: str | None) -> Report:
    if not bc.reports:
        raise HTTPException(404, "No report yet")
    if report_id is None:
        return bc.reports[-1]
    rep = next((x for x in bc.reports if x.id == report_id), None)
    if not rep:
        raise HTTPException(404, "Report not found")
    return rep


@app.get("/v1/billchecks/{bc_id}/report", **r)
def get_report(bc_id: str, report_id: str | None = None) -> Report:
    return _report(STORE.get(bc_id), report_id)


@app.post("/v1/billchecks/{bc_id}/report/release", **r)
def release(bc_id: str, body: ReleaseIn, report_id: str | None = None) -> Report:
    """A licensed costs lawyer has checked the report; the client may now see it."""
    rep = _report(STORE.get(bc_id), report_id)
    rep.status = "released"
    rep.reviewer_note = f"Reviewed by {body.reviewer}" + (f": {body.note}" if body.note else "")
    return rep


@app.get("/v1/billchecks/{bc_id}/letter", response_class=PlainTextResponse, **r)
def get_letter(bc_id: str, report_id: str | None = None) -> str:
    bc = STORE.get(bc_id)
    return pipeline.letter(bc, _report(bc, report_id))


@app.get("/v1/remedies/{jurisdiction}", **r)
def remedies(jurisdiction: str) -> Remedy:
    """How a client can formally challenge a bill in a region, with deadlines."""
    return remedy_for(jurisdiction)
