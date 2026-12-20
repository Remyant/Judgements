"""Data model for a Judgingly case as the engine sees it.

The website owns parties, signatures, payments and notifications. The engine
only needs what it takes to analyse a dispute and decide it.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


def _id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _now() -> datetime:
    return datetime.now(timezone.utc)


# Jurisdiction codes. US and CA states/provinces, AU states and EU member
# states are given as a suffix, e.g. "US-CA", "CA-ON", "AU-NSW", "EU-DE".
Jurisdiction = str
TOP_LEVEL = {"US", "CA", "AU", "NZ", "EU"}


class CaseStage(str, Enum):
    registered = "registered"
    evidence = "evidence"            # parties uploading
    analysed = "analysed"            # item 10 done
    scoped = "scoped"                # item 11 done
    quoted = "quoted"                # fee estimate issued
    final_call = "final_call"        # item 13: last call for evidence
    decided = "decided"              # item 15
    appeal = "appeal"                # item 16


class Party(BaseModel):
    id: str = Field(default_factory=lambda: _id("pty"))
    name: str
    role: Literal["claimant", "respondent", "other"]


class Document(BaseModel):
    id: str = Field(default_factory=lambda: _id("doc"))
    party_id: str
    title: str
    kind: Literal["contract", "correspondence", "invoice", "statement", "evidence", "submission", "other"] = "other"
    media_type: Literal["text/plain", "application/pdf"] = "text/plain"
    text: str | None = None              # for text/plain
    pdf_base64: str | None = None        # for application/pdf
    pages: int | None = None             # for PDFs, used in estimates
    round: int = 0                       # 0 = original hearing, n = appeal n
    uploaded_at: datetime = Field(default_factory=_now)


# ---------- item 10: where the parties agree and disagree ----------

class EvidenceRef(BaseModel):
    document_id: str
    locator: str = Field(description="Page, clause, paragraph or quoted phrase")


class PartyPosition(BaseModel):
    party_id: str
    position: str


class FactPoint(BaseModel):
    statement: str
    status: Literal["agreed", "disputed", "unaddressed"]
    positions: list[PartyPosition] = Field(default_factory=list)
    evidence: list[EvidenceRef] = Field(default_factory=list)


class Issue(BaseModel):
    id: str
    question: str = Field(description="The question the arbitrator must answer")
    kind: Literal["fact", "law", "mixed", "remedy"]
    claimant_position: str
    respondent_position: str
    agreed_facts: list[str] = Field(default_factory=list)
    disputed_facts: list[str] = Field(default_factory=list)
    evidence: list[EvidenceRef] = Field(default_factory=list)


DisputeType = Literal[
    "contract", "debt", "consumer", "negligence_or_injury", "property_or_neighbour", "tenancy",
    "employment", "business_or_partnership", "construction", "professional_fees", "intellectual_property",
    "defamation", "family_property", "inheritance", "other"]


class CauseOfAction(BaseModel):
    name: str = Field(description="e.g. breach of contract, negligence, nuisance, unjust enrichment, statutory claim")
    basis: Literal["contract", "tort", "statute", "equity_or_restitution", "property", "other"]
    pleaded_by: str = Field(description="party_id")


class IssueMap(BaseModel):
    dispute_summary: str
    dispute_type: DisputeType
    secondary_types: list[DisputeType]
    causes_of_action: list[CauseOfAction]
    has_underlying_contract: bool = Field(description="Is there a contract between the parties that the dispute is about")
    governing_law: Jurisdiction
    governing_law_basis: str = Field(description="Why this law applies: choice-of-law clause, place of the harm, location of property, place of work, parties' residence, or the law the submission agreement chose")
    facts: list[FactPoint]
    issues: list[Issue]
    remedies_sought: list[str]


# ---------- item 11: scope and information needed ----------

class InfoRequest(BaseModel):
    addressed_to: str = Field(description="party_id, or 'all'")
    request: str
    why_needed: str
    issue_ids: list[str]
    required: bool = Field(description="True if the issue cannot fairly be decided without it")


class OutOfScope(BaseModel):
    item: str
    reason: str


class ResearchQuery(BaseModel):
    jurisdiction: Jurisdiction
    query: str
    purpose: str


class ScopeAssessment(BaseModel):
    in_scope: list[str] = Field(description="Issues and claims the arbitration will decide")
    out_of_scope: list[OutOfScope]
    arbitrable: bool
    arbitrability_concerns: list[str] = Field(description="Limits on arbitrating this type of dispute in this jurisdiction, e.g. consumer or employment protections, family law, tenancy tribunals")
    suggested_forum_if_not_arbitrable: str
    info_requests: list[InfoRequest]
    ready_to_decide: bool
    research_queries: list[ResearchQuery]


# ---------- compute and fee ----------

class StageEstimate(BaseModel):
    stage: str
    input_tokens: int
    output_tokens: int
    cost_usd: float


class Estimate(BaseModel):
    documents: int
    pdf_pages: int
    document_tokens: int
    token_count_method: Literal["api", "heuristic"]
    stages: list[StageEstimate]
    research_calls: int
    compute_cost_usd: float
    margin_multiplier: float
    fee_usd: float
    split: dict[str, float] = Field(description="party_id -> share of fee")
    per_appeal_fee_usd: float
    notes: list[str]


# ---------- item 15: the reasoned outcome ----------

class Authority(BaseModel):
    """A legal source returned by a connector."""
    id: str                                   # stable within a case, e.g. "A3"
    source: str                               # connector name
    jurisdiction: Jurisdiction
    kind: Literal["case", "statute", "regulation", "treaty", "other"]
    title: str
    citation: str | None = None
    url: str | None = None
    date: str | None = None
    court: str | None = None
    excerpt: str = ""
    retrieved_at: datetime = Field(default_factory=_now)


class IssueFinding(BaseModel):
    issue_id: str
    question: str
    findings_of_fact: list[str]
    applicable_law: list[str]
    authority_ids: list[str]
    analysis: str
    conclusion: str
    evidence: list[EvidenceRef]
    confidence: Literal["high", "medium", "low"]


class Decision(BaseModel):
    id: str = Field(default_factory=lambda: _id("dec"))
    case_id: str
    round: int
    summary: str = Field(description="Plain-language summary at the top")
    orders: list[str] = Field(description="The decision: what each party must do or receive")
    reasons: list[IssueFinding]
    costs_and_fees: str
    authorities: list[Authority]
    unverified_citations: list[str] = Field(default_factory=list,
                                            description="Authorities cited by the model that the research step did not return")
    review_flags: list[str] = Field(default_factory=list)
    model: str
    created_at: datetime = Field(default_factory=_now)


class Case(BaseModel):
    id: str = Field(default_factory=lambda: _id("case"))
    title: str
    jurisdiction_hint: Jurisdiction | None = None
    dispute_type_hint: str | None = None
    parties: list[Party]
    claim: str = Field(description="The claimant's description of the dispute when registering it")
    agreement_text: str | None = Field(default=None, description="The signed arbitration agreement")
    stage: CaseStage = CaseStage.registered
    documents: list[Document] = Field(default_factory=list)
    issue_map: IssueMap | None = None
    scope: ScopeAssessment | None = None
    estimate: Estimate | None = None
    decisions: list[Decision] = Field(default_factory=list)
    appeals_used: int = 0
    max_appeals: int = 10
    appeal_grounds: dict[int, str] = Field(default_factory=dict)
    final_call_closed_by: list[str] = Field(default_factory=list, description="party_ids that have nothing more to file")

    @property
    def round(self) -> int:
        return self.appeals_used

    def party(self, role: str) -> list[Party]:
        return [p for p in self.parties if p.role == role]
