"""Offline stand-in for Claude, for tests and demos."""
from __future__ import annotations

import re


class FakeLLM:
    model = "fake-model"

    def __init__(self):
        self.calls: list[dict] = []

    def count_tokens(self, system, content):
        return None

    def structured(self, system, content, schema, effort="high", max_tokens=64000):
        self.calls.append({"schema": schema, "content": content, "effort": effort})
        props = schema["properties"]
        if "level" in props:
            return {
                "level": 3, "label": "Moderately complex",
                "reasons": ["Defended debt claim with a quality-of-goods defence."],
                "factors": [{"factor": "time and labour", "assessment": "Hours are high for the steps taken.",
                             "supports_fee": "against"},
                            {"factor": "complexity, novelty or difficulty", "assessment": "Ordinary commercial dispute.",
                             "supports_fee": "neutral"}],
                "expected_staffing": "One senior associate, partner supervision of about 10%.",
                "phases": [{"phase": "Pleadings", "reasonable_hours_low": 6, "reasonable_hours_high": 12, "note": ""}],
                "total_reasonable_hours_low": 25, "total_reasonable_hours_high": 40}
        if "entries" in props and "stated_total" in props:   # invoice extraction
            return {"number": "INV-7", "issued_on": "2026-03-01", "period_start": None, "period_end": None,
                    "stated_subtotal": None, "stated_tax": None, "stated_total": 1100.0,
                    "entries": [{"date": "2026-02-03", "timekeeper": "Jane Smith", "role": "Partner",
                                 "description": "Advice on claim", "kind": "time", "hours": 1.0, "rate": 650,
                                 "amount": 650},
                                {"date": "2026-02-04", "timekeeper": "", "role": None,
                                 "description": "Search fee", "kind": "disbursement", "hours": None, "rate": None,
                                 "amount": 350}]}
        if "entries" in props:                               # entry review
            bill = next(b["text"] for b in content if b.get("text", "").startswith("<bill>"))
            ask = content[-1]["text"]
            lo, hi = re.search(r"ids (E\d+) to (E\d+)", ask).groups()
            ids = [m for m in re.findall(r"^(E\d+) \|", bill, re.M)
                   if int(lo[1:]) <= int(m[1:]) <= int(hi[1:])]
            out = []
            for eid in ids:
                a = {"entry_id": eid, "task": "other", "reasonable_hours_low": 0.1, "reasonable_hours_high": 10,
                     "appropriate_role": "associate", "concern": "none", "duplicate_of": "", "note": ""}
                if eid == "E7":    # drafting a statement of claim: 6 h is above this reviewer's range
                    a.update(task="draft_pleading", reasonable_hours_low=3, reasonable_hours_high=5,
                             concern="excessive_time", note="Why did a short debt claim take 6 hours to draft?")
                if eid == "E9":    # partner settling a pleading: fine
                    a.update(appropriate_role="partner")
                if eid == "E1":
                    a.update(concern="seniority", appropriate_role="senior_associate",
                             note="Could the senior associate alone have run this first meeting?")
                out.append(a)
            out.append({"entry_id": "E999", "task": "other", "reasonable_hours_low": 0, "reasonable_hours_high": 0,
                        "appropriate_role": "other", "concern": "unnecessary", "duplicate_of": "", "note": "ghost"})
            return {"entries": out}
        raise AssertionError(f"unexpected schema {list(props)}")
