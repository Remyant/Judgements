"""HTTP interface the website calls. Run: uvicorn engine.api:app --port 8100

Storage is in-memory for the prototype; swap CaseStore for a database.
Auth: every request must carry `Authorization: Bearer $ENGINE_API_TOKEN`
(the website's server holds it; browsers never call the engine directly).
"""
from __future__ import annotations

import os
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel

from . import pipeline
from .llm import LLM, ClaudeLLM
from .models import Case, CaseStage, Document, Party
from .sources.connectors import LICENCE_ONLY
from .sources.research import Researcher

app = FastAPI(title="Judgingly engine", version="0.1.0",
              description="Legal research and decision engine: analysis, scope, estimate, decision, appeal.")


class CaseStore:
    def __init__(self):
        self.cases: dict[str, Case] = {}

    def get(self, case_id: str) -> Case:
        if case_id not in self.cases:
            raise HTTPException(404, "Case not found")
        return self.cases[case_id]


STORE = CaseStore()
_state: dict = {}


def get_llm() -> LLM:
    if "llm" not in _state:
        _state["llm"] = ClaudeLLM()
    return _state["llm"]


def get_researcher() -> Researcher:
    if "researcher" not in _state:
        _state["researcher"] = Researcher()
    return _state["researcher"]


def auth(authorization: str | None = Header(default=None)):
    token = os.environ.get("ENGINE_API_TOKEN")
    if token and authorization != f"Bearer {token}":
        raise HTTPException(401, "Bad or missing engine token")


# ------------------------------------------------------------ bodies ----

class PartyIn(BaseModel):
    name: str
    role: Literal["claimant", "respondent", "other"]


class CaseIn(BaseModel):
    title: str
    parties: list[PartyIn]
    claim: str
    agreement_text: str | None = None
    jurisdiction_hint: str | None = None
    dispute_type_hint: str | None = None
    max_appeals: int = 10


class DocumentIn(BaseModel):
    party_id: str
    title: str
    kind: Literal["contract", "correspondence", "invoice", "statement", "evidence", "submission", "other"] = "other"
    text: str | None = None
    pdf_base64: str | None = None
    pages: int | None = None


class EstimateIn(BaseModel):
    split: dict[str, float] | None = None
    count_tokens_with_api: bool = True


class AppealIn(BaseModel):
    party_id: str
    grounds: str


# ------------------------------------------------------------ routes ----

r = dict(dependencies=[Depends(auth)])


@app.get("/v1/sources")
def sources(researcher: Researcher = Depends(get_researcher)):
    """Which legal databases are configured, and what their terms allow."""
    return {"connectors": researcher.status(), "licence_only": LICENCE_ONLY}


@app.post("/v1/cases", status_code=201, **r)
def create_case(body: CaseIn) -> Case:
    if not any(p.role == "claimant" for p in body.parties) or not any(p.role == "respondent" for p in body.parties):
        raise HTTPException(422, "Need at least one claimant and one respondent")
    case = Case(title=body.title, claim=body.claim, agreement_text=body.agreement_text,
                jurisdiction_hint=body.jurisdiction_hint, dispute_type_hint=body.dispute_type_hint, max_appeals=body.max_appeals,
                parties=[Party(**p.model_dump()) for p in body.parties])
    STORE.cases[case.id] = case
    return case


@app.get("/v1/cases/{case_id}", **r)
def get_case(case_id: str) -> Case:
    return STORE.get(case_id)


@app.post("/v1/cases/{case_id}/documents", status_code=201, **r)
def add_document(case_id: str, body: DocumentIn) -> Document:
    case = STORE.get(case_id)
    if body.party_id not in {p.id for p in case.parties}:
        raise HTTPException(422, "Unknown party_id")
    if bool(body.text) == bool(body.pdf_base64):
        raise HTTPException(422, "Give exactly one of text or pdf_base64")
    if case.stage == CaseStage.decided:
        raise HTTPException(409, "Case is decided; open an appeal to add documents")
    doc = Document(**body.model_dump(), round=case.round,
                   media_type="application/pdf" if body.pdf_base64 else "text/plain")
    case.documents.append(doc)
    case.final_call_closed_by = [p for p in case.final_call_closed_by if p != body.party_id]
    if case.stage in (CaseStage.registered,):
        case.stage = CaseStage.evidence
    return doc


@app.post("/v1/cases/{case_id}/analyse", **r)
def analyse(case_id: str, llm: LLM = Depends(get_llm)):
    return pipeline.analyse(STORE.get(case_id), llm)


@app.post("/v1/cases/{case_id}/scope", **r)
def scope(case_id: str, llm: LLM = Depends(get_llm)):
    return pipeline.assess_scope(STORE.get(case_id), llm)


@app.post("/v1/cases/{case_id}/estimate", **r)
def estimate(case_id: str, body: EstimateIn | None = None, llm: LLM = Depends(get_llm)):
    body = body or EstimateIn()
    return pipeline.estimate(STORE.get(case_id), llm if body.count_tokens_with_api else None, split=body.split)


@app.post("/v1/cases/{case_id}/final-call/{party_id}", **r)
def close_final_call(case_id: str, party_id: str):
    """Item 13/14: a party confirms it has nothing more to provide."""
    case = STORE.get(case_id)
    if party_id not in {p.id for p in case.parties}:
        raise HTTPException(422, "Unknown party_id")
    if party_id not in case.final_call_closed_by:
        case.final_call_closed_by.append(party_id)
    case.stage = CaseStage.final_call
    waiting = [p.id for p in case.parties if p.id not in case.final_call_closed_by]
    return {"closed_by": case.final_call_closed_by, "waiting_on": waiting, "ready": not waiting}


@app.post("/v1/cases/{case_id}/decide", **r)
def decide(case_id: str, force: bool = False, llm: LLM = Depends(get_llm),
           researcher: Researcher = Depends(get_researcher)):
    case = STORE.get(case_id)
    waiting = [p.id for p in case.parties if p.id not in case.final_call_closed_by]
    if waiting and not force:
        raise HTTPException(409, f"Waiting for final call from: {', '.join(waiting)}")
    if case.scope and not case.scope.arbitrable and not force:
        raise HTTPException(409, "Dispute is not arbitrable: " + "; ".join(case.scope.arbitrability_concerns)
                            + (f" Suggested forum: {case.scope.suggested_forum_if_not_arbitrable}"
                               if case.scope.suggested_forum_if_not_arbitrable else ""))
    if case.scope and not case.scope.ready_to_decide and not force:
        raise HTTPException(409, "Required information is still outstanding; re-run scope after it arrives")
    return pipeline.decide(case, llm, researcher)


@app.post("/v1/cases/{case_id}/appeal", **r)
def appeal(case_id: str, body: AppealIn):
    """Opens appeal round n. Upload new documents, close the final call, then POST /appeal/decide."""
    case = STORE.get(case_id)
    try:
        n = pipeline.open_appeal(case, body.party_id)
    except pipeline.AppealError as e:
        raise HTTPException(409, str(e))
    case.appeal_grounds[n] = body.grounds
    return {"round": n, "appeals_left": case.max_appeals - n}


@app.post("/v1/cases/{case_id}/appeal/decide", **r)
def appeal_decide(case_id: str, force: bool = False, llm: LLM = Depends(get_llm),
                  researcher: Researcher = Depends(get_researcher)):
    case = STORE.get(case_id)
    if case.stage not in (CaseStage.appeal, CaseStage.final_call) or case.appeals_used == 0:
        raise HTTPException(409, "No open appeal")
    waiting = [p.id for p in case.parties if p.id not in case.final_call_closed_by]
    if waiting and not force:
        raise HTTPException(409, f"Waiting for final call from: {', '.join(waiting)}")
    grounds = case.appeal_grounds.get(case.appeals_used, "")
    return pipeline.decide_appeal(case, llm, researcher, grounds)
