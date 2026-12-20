"""Task taxonomy and starting time ranges for common legal tasks.

These ranges are a *starting heuristic* drawn from common costs-assessment
practice (short emails and calls in one or two 6-minute units, routine letters
under an hour, and so on). They are not a published scale. Use them for two
things only: to classify entries when no AI is available, and as guidance the
AI can depart from with reasons. Calibrate them against real assessed bills and
court scales (for example the NZ High Court Rules Schedule 3 time allocations,
or Australian court costs scales) before relying on them for money.
"""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Task:
    key: str
    label: str
    low: float            # hours, routine matter, one instance
    high: float
    role: str             # lowest role that would normally do it
    patterns: tuple[str, ...]


TASKS: tuple[Task, ...] = (
    Task("email_short", "Read or send a short email", 0.1, 0.2, "junior_lawyer",
         (r"\b(read|review|receive|note|perus\w*|consider)\w* (and \w+ )?(of )?(an? )?(short |brief )?(email|e-mail)\b",
          r"\b(email|e-mail) (to|from) \w+(?!.*\b(draft|advice|advis|detailed|letter)\b)",
          r"^(email|e-mail)s?\b")),
    Task("phone_short", "Short phone call", 0.1, 0.3, "junior_lawyer",
         (r"\b(tele\w*|phone|call)\b.{0,40}\b(with|to|from)\b", r"\bt/c\b", r"\bvoicemail\b")),
    Task("letter_routine", "Routine letter", 0.2, 0.6, "junior_lawyer",
         (r"\b(letter|correspondence) (to|from)\b",)),
    Task("advice_letter", "Substantive advice letter", 0.75, 3.0, "associate",
         (r"\b(advice|advis\w*) (letter|memo\w*)\b", r"\bletter of advice\b", r"\bdraft\w* advice\b")),
    Task("client_conference", "Conference with client", 0.5, 2.0, "associate",
         (r"\b(conference|meeting|conf)\b.{0,30}\bclient\b", r"\bclient\b.{0,20}\b(conference|meeting)\b",
          r"\battend\w* (on )?client\b")),
    Task("internal_conference", "Internal discussion between firm staff", 0.1, 0.5, "junior_lawyer",
         (r"\b(conf\w*|discuss\w*|meet\w*|confer\w*) with (partner|associate|colleague|senior|supervis\w*|team|[A-Z]{2,3}\b)",
          r"\binternal (meeting|conference|discussion)\b", r"\b(instruct|brief)\w* (junior|paralegal|clerk)\b")),
    Task("file_review", "Review file or documents", 0.3, 2.0, "associate",
         (r"\b(review|perus\w*|consider|read)\w*\b.{0,30}\b(file|documents?|brief|material|papers|bundle)\b",)),
    Task("research", "Legal research", 0.5, 3.0, "associate",
         (r"\bresearch\w*\b",)),
    Task("draft_simple", "Draft a short or standard document", 0.3, 1.5, "junior_lawyer",
         (r"\bdraft\w*\b.{0,30}\b(consent orders?|notice|authority|form|short|standard|undertaking|cover)\b",)),
    Task("draft_contract", "Draft or amend an agreement", 1.0, 5.0, "associate",
         (r"\b(draft|amend|revis|mark)\w*\b.{0,30}\b(agreement|contract|deed|lease|terms)\b",)),
    Task("draft_pleading", "Draft a pleading or originating document", 2.0, 8.0, "associate",
         (r"\b(draft|prepar)\w*\b.{0,30}\b(statement of claim|defence|defense|complaint|pleading|application|petition|cross-claim|reply)\b",)),
    Task("draft_affidavit", "Draft an affidavit or witness statement", 1.5, 6.0, "associate",
         (r"\b(draft|prepar|settl)\w*\b.{0,30}\b(affidavit|witness statement|statement of evidence|declaration)\b",)),
    Task("draft_submissions", "Draft written submissions or a brief", 2.0, 10.0, "associate",
         (r"\b(draft|prepar|settl)\w*\b.{0,30}\b(submissions?|outline|brief to counsel|memorandum of law|factum)\b",)),
    Task("discovery", "Discovery or disclosure review", 1.0, 6.0, "junior_lawyer",
         (r"\b(discovery|disclosure|subpoena\w*|production)\b",)),
    Task("court_short", "Short court appearance (mention, directions)", 0.5, 2.0, "associate",
         (r"\b(mention|directions|callover|case management|status conference)\b",)),
    Task("hearing", "Hearing or trial attendance (per day)", 5.0, 8.0, "associate",
         (r"\b(attend\w*|appear\w*)\b.{0,30}\b(hearing|trial|court)\b",)),
    Task("hearing_prep", "Preparation for hearing", 1.0, 6.0, "associate",
         (r"\bprepar\w*\b.{0,30}\b(for )?(hearing|trial|mediation|cross)\b",)),
    Task("negotiation", "Negotiation or mediation", 1.0, 6.0, "associate",
         (r"\b(mediation|negotiat\w*|settlement conference)\b",)),
    Task("travel", "Travel", 0.25, 2.0, "junior_lawyer", (r"\btravel\w*\b",)),
    Task("conveyancing", "Conveyancing step", 0.2, 1.5, "paralegal",
         (r"\b(settlement|searches|title search|exchange|transfer|stamp duty|pexa)\b",)),
    Task("will", "Will or estate document", 0.5, 3.0, "associate",
         (r"\b(will|codicil|power of attorney|probate)\b",)),
    Task("clerical", "Clerical or administrative work", 0.0, 0.0, "secretary", ()),
    Task("billing", "Preparing or discussing the firm's own bill", 0.0, 0.0, "secretary", ()),
    Task("other", "Other", 0.0, 0.0, "other", ()),
)

BY_KEY = {t.key: t for t in TASKS}

# Multiplier on the routine range for the matter's complexity level (1-5).
COMPLEXITY_MULTIPLIER = {1: 0.75, 2: 1.0, 3: 1.4, 4: 2.0, 5: 3.0}

COMPLEXITY_LABEL = {1: "Routine", 2: "Standard", 3: "Moderately complex", 4: "Complex", 5: "Exceptional"}

# Default complexity by matter type, used when there is no AI assessment and the
# client gave no view. Deliberately middling.
DEFAULT_COMPLEXITY = {"conveyancing": 1, "wills_estates": 2, "immigration": 2, "property": 2,
                      "employment": 3, "family": 3, "criminal": 3, "commercial": 3, "litigation": 3,
                      "personal_injury": 3, "insolvency": 3, "intellectual_property": 4, "regulatory": 3,
                      "other": 3}

ROLE_RANK = {"secretary": 0, "law_clerk": 1, "paralegal": 1, "junior_lawyer": 2, "associate": 3,
             "senior_associate": 4, "special_counsel": 5, "partner": 6, "barrister": 6, "other": 3}

# Clerical tasks: pure overhead, normally not chargeable at all.
OVERHEAD = re.compile(
    r"\b(photocop\w*|scann\w*|printing|print(ed)? (out|copies|documents)|collat\w*|paginat\w*|binding|"
    r"diar(y|ise|ised|ising)|calendar\w*|book(ed|ing)? (a |the )?(room|courier|meeting room|flights?)|"
    r"(open|opened|opening|close|closed|closing) (of )?(new )?file|conflicts? check|data entry|"
    r"organis\w* (the )?file|update\w* (the )?(file|database|system)|archiv\w*|"
    r"arrang\w* (a )?(courier|meeting|appointment)|schedul\w* (a )?(meeting|call|appointment))\b", re.I)

# Clerical-but-recoverable steps: should be at a clerk's rate, not a lawyer's.
CLERK_RATE = re.compile(r"\b(e-?fil\w*|^\s*fil(e|ed|ing)\b.{0,40}\b(court|registry|tribunal)|"
                        r"lodg\w*|serv(e|ed|ice) (the |of )?\w*\s?(on|upon)|courier\w*|"
                        r"index\w* (the )?(bundle|documents)|prepar\w* (the )?(bundle|index))\b", re.I)

BILLING = re.compile(r"\b(prepar\w*|draft\w*|review\w*|send\w*|finalis\w*) (the |our |an? )?(invoice|tax invoice|account|bill)(?! of costs)\b|"
                     r"\bbilling\b|\b(invoice|account|bill|fees?) (query|queries|enquiry|dispute)\b|"
                     r"\bdiscuss\w* (the |our )?(invoice|account|fees|bill)(?! of costs)\b", re.I)

VAGUE = re.compile(r"^\s*(attend\w* to (the )?(file|matter)|work on (the )?(file|matter)|"
                   r"(attention|attendances?|services|professional services|legal services|general|various|misc\w*)"
                   r"( (to|on|re|regarding) (the )?(file|matter))?|review(ed)?( file| matter)?|"
                   r"file (review|work)|correspondence|preparation|research)\s*\.?\s*$", re.I)

READING_IN = re.compile(r"\b(read\w* in|get(ting)? up to speed|familiari[sz]\w*|induct\w*|train\w*|"
                        r"brief\w* new (lawyer|solicitor|associate)|handover|hand-over|learn\w*)\b", re.I)

ATTENDANCE = re.compile(r"\b(meet\w*|meeting|conference|conf|call|attend\w*|hearing|mediation|mention|trial)\b", re.I)

OVERHEAD_DISB = re.compile(r"\b(sundr\w*|admin\w* (fee|charge)|office (expense|charge)s?|file (opening|management|storage) fee|"
                           r"technology fee|stationery|postage and petties|petty|general disbursements?)\b", re.I)


def classify(description: str) -> str:
    """Best-guess task category from the narrative. 'other' when unsure."""
    d = description or ""
    if BILLING.search(d):
        return "billing"
    if OVERHEAD.search(d):
        return "clerical"
    for t in TASKS:
        if any(re.search(p, d, re.I) for p in t.patterns):
            return t.key
    return "other"


def reasonable_range(task: str, complexity: int) -> tuple[float, float] | None:
    t = BY_KEY.get(task)
    if not t or t.key in ("other", "travel", "hearing"):
        return None   # travel and hearings take as long as they take; judge by context
    m = COMPLEXITY_MULTIPLIER.get(complexity, 1.0)
    return round(t.low * m, 2), round(t.high * m, 2)


def task_table(complexity: int) -> str:
    """The table, for the AI prompt."""
    m = COMPLEXITY_MULTIPLIER.get(complexity, 1.0)
    rows = [f"- {t.key}: {t.label}; about {t.low*m:.1f}-{t.high*m:.1f} h; usually done by {t.role} or similar"
            for t in TASKS if t.key not in ("other",)]
    return "\n".join(rows)
