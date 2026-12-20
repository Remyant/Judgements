"""Offline stand-ins for Claude and the legal databases, for tests and demos."""
from __future__ import annotations

from engine.models import Authority
from engine.sources.base import LegalSource, SourceInfo


class FakeLLM:
    model = "fake-model"

    def __init__(self, arbitrable: bool = True):
        self.calls: list[dict] = []
        self.arbitrable = arbitrable

    def count_tokens(self, system, content):
        return None

    def structured(self, system, content, schema, effort="high", max_tokens=64000):
        self.calls.append({"schema": schema, "content": content, "effort": effort})
        props = schema["properties"]
        docs = [b["text"].split('"')[1] for b in content if b.get("type") == "text" and b["text"].startswith("<document id=")]
        d0 = docs[0] if docs else "doc_x"
        if "facts" in props:
            return {
                "dispute_summary": "A web developer says a client owes the final 40% of a fixed fee; the client says the site was late and defective.",
                "dispute_type": "contract", "secondary_types": ["consumer"],
                "causes_of_action": [{"name": "breach of contract", "basis": "contract", "pleaded_by": "claimant"}],
                "has_underlying_contract": True, "governing_law": "AU-NSW", "governing_law_basis": "Clause 14 chooses New South Wales law.",
                "facts": [
                    {"statement": "The contract price was AUD 20,000.", "status": "agreed",
                     "positions": [], "evidence": [{"document_id": d0, "locator": "cl 3"}]},
                    {"statement": "The site was delivered on 1 March.", "status": "disputed",
                     "positions": [{"party_id": "claimant", "position": "1 March"}, {"party_id": "respondent", "position": "22 March"}],
                     "evidence": []}],
                "issues": [{"id": "I1", "question": "Is the final instalment of AUD 8,000 payable?", "kind": "mixed",
                            "claimant_position": "Yes, delivery accepted.", "respondent_position": "No, defects not fixed.",
                            "agreed_facts": ["Price AUD 20,000"], "disputed_facts": ["Delivery date"], "evidence": []}],
                "remedies_sought": ["AUD 8,000 plus interest"]}
        if "info_requests" in props:
            return {"in_scope": ["I1"], "out_of_scope": [{"item": "defamation claim", "reason": "not covered by the agreement"}],
                    "arbitrable": self.arbitrable,
                    "arbitrability_concerns": [] if self.arbitrable else ["Residential tenancy matters are reserved to NCAT"],
                    "suggested_forum_if_not_arbitrable": "" if self.arbitrable else "NSW Civil and Administrative Tribunal",
                    "info_requests": [], "ready_to_decide": True,
                    "research_queries": [{"jurisdiction": "AU", "query": "Australian Consumer Law guarantees services",
                                          "purpose": "I1"}]}
        if "orders" in props:
            return {"summary": "The client must pay AUD 7,000.",
                    "orders": ["Respondent pays claimant AUD 7,000 within 14 days."],
                    "reasons": [{"issue_id": "I1", "question": "Is the final instalment payable?",
                                 "findings_of_fact": ["Delivered 22 March."],
                                 "applicable_law": ["Consumer guarantee of due care and skill"],
                                 "authority_ids": ["A1", "A99"],
                                 "analysis": "Minor defects justify a deduction, cf Smith v Jones.",
                                 "conclusion": "Payable less AUD 1,000.",
                                 "evidence": [{"document_id": d0, "locator": "cl 3"}], "confidence": "medium"}],
                    "costs_and_fees": "Shared equally.", "review_flags": []}
        raise AssertionError(f"unexpected schema {list(props)}")


class FakeSource(LegalSource):
    info = SourceInfo(name="fake-au", jurisdictions=("AU",), kinds=("statute",), needs_key=None,
                      commercial_use="test", docs="")

    def search(self, query, jurisdiction, limit=5):
        return [Authority(id="", source="fake-au", jurisdiction="AU", kind="statute",
                          title="Competition and Consumer Act 2010", citation="C2004A00109",
                          excerpt="Schedule 2, s 60: services must be rendered with due care and skill.")]
