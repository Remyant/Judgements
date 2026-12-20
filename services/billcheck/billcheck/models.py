"""Data model for a lawyer bill check.

A client describes the matter and what they agreed with the law firm, uploads
one or more invoices, and gets a report of possible discrepancies. Wording is
deliberately cautious: the report lists *possible* discrepancies and queries,
never allegations of fraud, and it stays private to the client.
"""
from __future__ import annotations

import uuid
import datetime as dt
from datetime import datetime, timezone
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


def _id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _now() -> datetime:
    return datetime.now(timezone.utc)


Role = Literal["partner", "special_counsel", "senior_associate", "associate", "junior_lawyer",
               "paralegal", "law_clerk", "secretary", "barrister", "other"]

MatterType = Literal["litigation", "family", "criminal", "employment", "commercial", "property",
                     "conveyancing", "wills_estates", "immigration", "personal_injury",
                     "insolvency", "intellectual_property", "regulatory", "other"]


# ------------------------------------------------------------ inputs ----

class Timekeeper(BaseModel):
    """A person who bills time on the matter, with the rate the client agreed to."""
    name: str
    initials: str | None = None
    role: Role = "other"
    agreed_rate: float | None = Field(default=None, description="Agreed hourly rate, before tax")


class Engagement(BaseModel):
    """What the client agreed with the law firm (costs agreement / engagement letter)."""
    timekeepers: list[Timekeeper] = Field(default_factory=list)
    billing_increment_minutes: int = Field(default=6, description="Agreed time unit: 6 is usual in AU/NZ/CA/US")
    estimate_total: float | None = Field(default=None, description="Total estimate of costs the firm gave")
    estimate_revised: float | None = Field(default=None, description="Latest revised estimate, if any")
    fixed_fee: float | None = None
    start_date: dt.date | None = None
    end_date: dt.date | None = None
    tax_rate: float | None = Field(default=None, description="GST/VAT/HST rate as a fraction, e.g. 0.10")
    agreement_text: str | None = Field(default=None, description="Text of the costs agreement, if supplied")


class Entry(BaseModel):
    id: str = Field(description="E1, E2 ... unique within the bill check")
    invoice_id: str = ""
    date: dt.date | None = None
    timekeeper: str = ""
    role: Role | None = None
    description: str = ""
    kind: Literal["time", "disbursement", "fixed"] = "time"
    hours: float | None = None
    rate: float | None = None
    amount: float = 0.0
    task_code: str | None = Field(default=None, description="UTBMS/LEDES task code if the bill has one")
    redacted: bool = Field(default=False, description="Client redacted the narrative to protect privilege")


class Invoice(BaseModel):
    id: str = Field(default_factory=lambda: _id("inv"))
    number: str | None = None
    issued_on: dt.date | None = None
    period_start: dt.date | None = None
    period_end: dt.date | None = None
    stated_subtotal: float | None = None
    stated_tax: float | None = None
    stated_total: float | None = None
    source_format: Literal["entries", "csv", "ledes1998b", "text", "pdf"] = "entries"
    entries: list[Entry] = Field(default_factory=list)
    uploaded_at: datetime = Field(default_factory=_now)


class Matter(BaseModel):
    """What the client tells us about the legal work they were billed for."""
    title: str
    description: str = Field(description="What the lawyer was engaged to do, and what happened")
    matter_type: MatterType = "other"
    jurisdiction: str = Field(description="AU-NSW, NZ, CA-ON, US-CA, EU-DE ...")
    law_firm: str | None = None
    amount_at_stake: float | None = None
    currency: str = "AUD"
    outcome: str | None = None
    urgency: Literal["normal", "urgent", "very_urgent"] = "normal"
    client_complexity_view: Literal[1, 2, 3, 4, 5] | None = Field(
        default=None, description="Client's own view of complexity, 1 routine to 5 exceptional")


# ------------------------------------------------- AI-facing outputs ----

class FactorScore(BaseModel):
    """One recognised fair-fee factor (time, skill, complexity, urgency, importance,
    experience, estimate, market rate) and how it bears on this bill."""
    factor: str
    assessment: str
    supports_fee: Literal["supports", "neutral", "against"]


class PhaseHours(BaseModel):
    phase: str
    reasonable_hours_low: float
    reasonable_hours_high: float
    note: str


class ComplexityAssessment(BaseModel):
    level: Literal[1, 2, 3, 4, 5] = Field(description="1 routine, 2 standard, 3 moderately complex, 4 complex, 5 exceptional")
    label: str
    reasons: list[str]
    factors: list[FactorScore]
    expected_staffing: str = Field(description="Who should reasonably do the work: seniority and number of lawyers")
    phases: list[PhaseHours]
    total_reasonable_hours_low: float
    total_reasonable_hours_high: float


class EntryAssessment(BaseModel):
    entry_id: str
    task: str = Field(description="Task category from the list given")
    reasonable_hours_low: float
    reasonable_hours_high: float
    appropriate_role: Role
    concern: Literal["none", "excessive_time", "unnecessary", "seniority", "vague", "clerical",
                     "duplicate", "block_billing", "outside_scope"]
    duplicate_of: str = Field(description="Entry id this repeats, or empty")
    note: str = Field(description="One or two plain sentences; empty if no concern")


class EntryReview(BaseModel):
    entries: list[EntryAssessment]


# ------------------------------------------------------------ report ----

class Category(str, Enum):
    arithmetic = "arithmetic"
    invoice_total = "invoice_total"
    rate_mismatch = "rate_mismatch"
    rate_increase = "rate_increase"
    duplicate = "duplicate"
    multiple_attendance = "multiple_attendance"
    internal_conference = "internal_conference"
    block_billing = "block_billing"
    unit_inflation = "unit_inflation"
    rounding_pattern = "rounding_pattern"
    excessive_daily_hours = "excessive_daily_hours"
    clerical_work = "clerical_work"
    overhead_disbursement = "overhead_disbursement"
    billing_for_billing = "billing_for_billing"
    vague_description = "vague_description"
    training_or_reading_in = "training_or_reading_in"
    outside_engagement = "outside_engagement"
    estimate_overrun = "estimate_overrun"
    excessive_time = "excessive_time"
    unnecessary_work = "unnecessary_work"
    seniority_mismatch = "seniority_mismatch"
    redacted = "redacted"


class Finding(BaseModel):
    id: str
    category: Category
    severity: Literal["high", "medium", "low", "info"]
    title: str
    explanation: str
    entry_ids: list[str] = Field(default_factory=list)
    amount_billed: float = Field(default=0.0, description="Total billed on the entries concerned")
    likely_overcharge: float = Field(default=0.0, description="Amount that looks wrong on the face of the bill")
    queried: float = Field(default=0.0, description="Amount the firm should be asked to justify")
    basis: str = Field(default="", description="Principle or rule the finding rests on")
    source: Literal["rules", "benchmark", "ai"] = "rules"


class EntryOutcome(BaseModel):
    entry_id: str
    billed: float
    likely_overcharge: float
    queried: float
    finding_ids: list[str]


class Remedy(BaseModel):
    jurisdiction: str
    regime: str
    fairness_test: str
    steps: list[str]
    deadlines: list[str]
    sources: list[str]
    verify_note: str


class Report(BaseModel):
    id: str = Field(default_factory=lambda: _id("rpt"))
    billcheck_id: str
    mode: Literal["rules", "ai"]
    status: Literal["draft", "awaiting_costs_lawyer", "released"] = "draft"
    currency: str
    headline: str
    billed_total: float
    likely_overcharge: float
    queried: float
    fair_range_low: float = Field(description="Billed minus likely overcharge minus everything queried")
    fair_range_high: float = Field(description="Billed minus likely overcharge")
    complexity: ComplexityAssessment | None = None
    findings: list[Finding]
    entries: list[EntryOutcome]
    counts: dict[str, int]
    remedy: Remedy
    limitations: list[str]
    reviewer_note: str | None = None
    model: str | None = None
    created_at: datetime = Field(default_factory=_now)


class BillCheck(BaseModel):
    id: str = Field(default_factory=lambda: _id("bc"))
    client_name: str
    matter: Matter
    engagement: Engagement = Field(default_factory=Engagement)
    invoices: list[Invoice] = Field(default_factory=list)
    reports: list[Report] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=_now)

    def all_entries(self) -> list[Entry]:
        return [e for inv in self.invoices for e in inv.entries]

    def next_entry_id(self) -> int:
        return len(self.all_entries()) + 1
