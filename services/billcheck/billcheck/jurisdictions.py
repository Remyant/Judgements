"""How a client can formally challenge a lawyer's bill, by region.

Researched 20 Dec 2026 from the sources listed against each entry. Every entry
carries a note that a licensed costs lawyer should confirm it before launch:
deadlines and thresholds change, and some regions (US states, Canadian
provinces, EU member states) each have their own regime.
"""
from __future__ import annotations

from .models import Remedy

VERIFY = "Summary only, researched December 2026. Have a costs lawyer confirm it before you rely on a deadline."

UNIFORM_LAW = dict(
    regime="Legal Profession Uniform Law (NSW, Victoria and WA)",
    fairness_test=("Legal costs must be proportionately and reasonably incurred, and proportionate and reasonable "
                   "in amount (s 172). Relevant matters include the lawyer's skill, experience and seniority, the "
                   "complexity, novelty or difficulty of the issues, the labour and responsibility involved, urgency, "
                   "time spent, the quality of the work, and the retainer and the client's instructions. The firm "
                   "must disclose its basis of charging and an estimate of total costs, and update it if it changes "
                   "significantly (ss 174-175)."),
    steps=[
        "Ask the firm in writing for an itemised bill if you got a lump-sum bill (Uniform Law s 187).",
        "Raise the possible discrepancies in this report with the firm and ask for a written explanation or reduction.",
        "If unresolved, lodge a costs dispute with the local regulator (NSW Office of the Legal Services Commissioner, "
        "Victorian Legal Services Board + Commissioner, or WA Legal Practice Board) for an informal resolution.",
        "Or apply to the court's costs assessment service (in NSW, the Supreme Court) for a binding costs assessment.",
        "If an assessment cuts the bill by 15% or more, the firm usually pays the costs of the assessment (s 204).",
    ],
    deadlines=[
        "Costs dispute with the regulator: generally within 60 days after the costs become payable.",
        "Costs assessment: within 12 months after the bill was given or payment was requested (s 198); later only if "
        "the tribunal finds it just and fair.",
    ],
    sources=["https://www.lawsociety.com.au/sites/default/files/2019-04/COSTS_CH04_170419_v2.pdf",
             "https://www.olsc.nsw.gov.au/", "https://supremecourt.nsw.gov.au/practice-procedure/costs/faqs-assessment.html"],
)

REMEDIES: dict[str, dict] = {
    "AU-NSW": UNIFORM_LAW, "AU-VIC": UNIFORM_LAW, "AU-WA": UNIFORM_LAW,
    "AU-QLD": dict(
        regime="Legal Profession Act 2007 (Qld)",
        fairness_test="Costs must be fair and reasonable, considering the work, its complexity, the skill and seniority "
                      "required, urgency, the costs agreement and the disclosure the firm gave.",
        steps=["Ask the firm for an itemised bill and an explanation of the queried items.",
               "Contact the Legal Services Commission about a costs dispute.",
               "Apply to the Supreme Court for a costs assessment by a costs assessor."],
        deadlines=["Costs assessment: generally within 12 months after the bill or request for payment."],
        sources=["https://www.courts.qld.gov.au/courts/supreme-court/costs-assessment-legal-fees",
                 "https://www.lsc.qld.gov.au/"]),
    "AU": dict(
        regime="State or territory legal profession law",
        fairness_test="Every Australian state requires legal costs to be fair and reasonable and disclosed in advance.",
        steps=["Ask the firm for an itemised bill and an explanation.",
               "Contact your state or territory legal services regulator about a costs dispute.",
               "Apply to the Supreme Court (or the body your state names) for a costs assessment."],
        deadlines=["Usually 60 days for a regulator costs dispute and 12 months for a costs assessment; check your state."],
        sources=["https://www.courts.qld.gov.au/courts/supreme-court/costs-assessment-legal-fees"]),
    "NZ": dict(
        regime="Lawyers and Conveyancers Act 2006; Rules of Conduct and Client Care for Lawyers, rule 9",
        fairness_test=("A fee must be fair and reasonable (rule 9). Factors in rule 9.1 include time and labour, skill, "
                       "importance to the client, urgency, complexity, the lawyer's experience and reputation, any "
                       "quote or estimate, and the fee customarily charged in the market for similar work."),
        steps=["Raise the possible discrepancies with the firm and ask for a written explanation or reduction.",
               "Complain to the New Zealand Law Society Lawyers Complaints Service; a Standards Committee can "
               "review the fee and order a reduction or refund.",
               "If unhappy with the Standards Committee's decision, apply to the Legal Complaints Review Officer."],
        deadlines=["Standards Committees will not normally consider bills under NZD 2,000 (excluding GST) or more "
                   "than two years old, unless there are special circumstances."],
        sources=["https://www.lawsociety.org.nz/for-the-public/legal-fees-and-billing/how-the-standards-committees-assess-complaints-about-fees/"]),
    "CA-ON": dict(
        regime="Solicitors Act, R.S.O. 1990, c. S.15 (assessment of a solicitor's account)",
        fairness_test=("The account must be fair and reasonable. Assessment officers weigh the Cohen v Kealey & Blaney "
                       "factors: time spent, legal complexity, responsibility assumed, monetary value at stake, "
                       "importance to the client, skill and competence shown, results achieved, the client's ability "
                       "to pay, and the client's reasonable expectation of the fee. Office overhead is not "
                       "chargeable, and the lawyer bears the onus of proving the account is fair."),
        steps=["Raise the possible discrepancies with the firm and ask for an explanation or reduction.",
               "Obtain a requisition for assessment from the Superior Court of Justice.",
               "If one-sixth or more is taken off the account on assessment, the lawyer generally pays the costs of "
               "the assessment (Solicitors Act s 11)."],
        deadlines=["As of right within 30 days of the account being delivered.",
                   "Within 12 months of delivery with the court's leave (an order).",
                   "After 12 months, or after payment, only in special circumstances."],
        sources=["https://www.ontario.ca/laws/statute/90s15",
                 "https://www.slaw.ca/2024/10/02/assessing-lawyer-accounts-good-points-to-remember/"]),
    "CA-BC": dict(
        regime="Legal Profession Act (BC), review of a lawyer's bill by a registrar",
        fairness_test="The registrar considers whether the fees are reasonable for the work, its complexity, the skill "
                      "and time required, the result, and any agreement.",
        steps=["Raise the possible discrepancies with the firm.",
               "File for a review of the lawyer's bill before a registrar of the Supreme Court."],
        deadlines=["Generally within 12 months of the bill being delivered."],
        sources=["https://www.lawsociety.bc.ca/"]),
    "CA": dict(
        regime="Provincial assessment or taxation of lawyers' accounts",
        fairness_test="Every province lets a client have a court officer assess whether a lawyer's account is fair "
                      "and reasonable, using factors like those in Cohen v Kealey & Blaney.",
        steps=["Raise the possible discrepancies with the firm.",
               "Apply to your province's court assessment officer or review officer, or your law society's fee "
               "mediation service (in Quebec, the Barreau's conciliation and arbitration of accounts)."],
        deadlines=["Deadlines are short in some provinces (Ontario: 30 days as of right). Act quickly."],
        sources=["https://www.slaw.ca/2024/10/02/assessing-lawyer-accounts-good-points-to-remember/"]),
    "US": dict(
        regime="State rules of professional conduct (ABA Model Rule 1.5) and state bar fee arbitration",
        fairness_test=("A lawyer may not charge an unreasonable fee (Model Rule 1.5(a): time and labour, novelty and "
                       "difficulty, skill, customary fee, amount involved and results, time limits, relationship, "
                       "experience and ability, fixed or contingent). ABA Formal Opinion 93-379 says a lawyer may not "
                       "bill more time than actually spent, bill two clients for the same hours, or charge overhead as "
                       "a fee. Courts reviewing fees cut block-billed and quarter-hour-inflated time when tied to the "
                       "affected entries (Welch v. Metropolitan Life, 480 F.3d 942 (9th Cir. 2007)) and expect "
                       "'billing judgment' (Hensley v. Eckerhart, 461 U.S. 424 (1983))."),
        steps=["Raise the possible discrepancies with the firm in writing and ask for an explanation or credit.",
               "Use your state bar's fee dispute (fee arbitration) program. In California, the Mandatory Fee "
               "Arbitration Act lets the client require arbitration before the lawyer can sue for fees.",
               "If you are being sued for fees, raise the discrepancies as a defence and consider a fee auditor."],
        deadlines=["Program deadlines vary by state. In California, ask for arbitration within 30 days of the "
                   "lawyer's notice of the right to arbitrate, or you can lose the right to insist on it."],
        sources=["https://www.americanbar.org/groups/professional_responsibility/publications/model_rules_of_professional_conduct/rule_1_5_fees/",
                 "https://law.justia.com/cases/federal/appellate-courts/F3/480/942/617151/"]),
    "EU": dict(
        regime="National bar rules, the CCBE Code of Conduct, and the Unfair Contract Terms Directive 93/13/EEC",
        fairness_test=("Fees must be fully disclosed, fair and reasonable (CCBE Code art 3.4). For consumers, the CJEU "
                       "held in D.V. v M.A. (C-395/21, 12 January 2023) that an hourly-rate clause is not transparent "
                       "unless the client was given enough information beforehand, such as an estimate of hours, to "
                       "judge the likely total cost."),
        steps=["Raise the possible discrepancies with the firm and ask whether you were given an estimate.",
               "Use the national fee dispute body: in Germany the Rechtsanwaltskammer (fee opinion) or the "
               "Schlichtungsstelle der Rechtsanwaltschaft; in France the bâtonnier (contestation d'honoraires); in "
               "Ireland the Legal Costs Adjudicator; elsewhere the national or regional bar."],
        deadlines=["Deadlines vary by member state; some are short. Check with the national bar."],
        sources=["https://curia.europa.eu/jcms/upload/docs/application/pdf/2023-01/cp230010en.pdf",
                 "https://www.ccbe.eu/"]),
}


def remedy_for(jurisdiction: str) -> Remedy:
    j = (jurisdiction or "").upper()
    key = j if j in REMEDIES else j.split("-")[0] if j.split("-")[0] in REMEDIES else None
    if key is None:
        return Remedy(jurisdiction=j, regime="Unknown region",
                      fairness_test="Most legal systems require a lawyer's fee to be fair, reasonable and disclosed.",
                      steps=["Raise the possible discrepancies with the firm.", "Ask the local bar or law society about fee disputes."],
                      deadlines=["Unknown: act promptly."], sources=[], verify_note=VERIFY)
    return Remedy(jurisdiction=j, verify_note=VERIFY, **REMEDIES[key])


FAIR_FEE_FACTORS = ["time and labour", "skill required", "complexity, novelty or difficulty", "urgency",
                    "importance to the client and amount at stake", "experience and seniority of the lawyers",
                    "any estimate or quote given", "market rate for similar work", "results achieved"]
