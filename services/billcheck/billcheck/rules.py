"""Deterministic checks a costs assessor or fee auditor would run on any bill.

These need no AI, so they are cheap, repeatable and explainable. Each check
returns findings plus, per entry, how much looks wrong on its face
("likely overcharge") and how much the firm should be asked to justify
("queried"). The report never counts the same dollar twice: per entry it takes
the largest amount any one finding puts on it.
"""
from __future__ import annotations

import re
from collections import defaultdict
from itertools import combinations

from . import benchmarks as B
from .models import BillCheck, Category, Entry, Finding

Hit = tuple[Finding, dict[str, tuple[float, float]]]   # finding, {entry_id: (likely, queried)}


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", (text or "").lower())).strip()


def _tokens(text: str) -> set[str]:
    stop = {"the", "a", "an", "to", "of", "and", "re", "with", "for", "on", "in", "from", "regarding"}
    return {w for w in _norm(text).split() if w not in stop}


def _jaccard(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    return len(ta & tb) / len(ta | tb) if ta and tb else 0.0


def _money(x: float) -> float:
    return round(x + 0.0, 2)


class _Ctx:
    def __init__(self, bc: BillCheck, complexity: int):
        self.bc = bc
        self.entries = bc.all_entries()
        self.time = [e for e in self.entries if e.kind == "time" and e.hours]
        self.complexity = complexity
        self.n = 0
        self.hits: list[Hit] = []
        self.cur = bc.matter.currency
        tks = bc.engagement.timekeepers
        self.tk = {}
        for t in tks:
            self.tk[t.name.strip().lower()] = t
            if t.initials:
                self.tk[t.initials.strip().lower()] = t

    def timekeeper(self, e: Entry):
        return self.tk.get((e.timekeeper or "").strip().lower())

    def role(self, e: Entry) -> str | None:
        t = self.timekeeper(e)
        return e.role or (t.role if t else None)

    def add(self, category: Category, severity: str, title: str, explanation: str, basis: str,
            per_entry: dict[str, tuple[float, float]], source: str = "rules", entries: list[Entry] | None = None):
        self.n += 1
        ids = list(dict.fromkeys([e.id for e in (entries or [])] + list(per_entry)))
        billed = sum(e.amount for e in self.entries if e.id in ids)
        f = Finding(id=f"F{self.n}", category=category, severity=severity, title=title, explanation=explanation,
                    entry_ids=ids, amount_billed=_money(billed),
                    likely_overcharge=_money(sum(v[0] for v in per_entry.values())),
                    queried=_money(sum(v[1] for v in per_entry.values())), basis=basis, source=source)
        self.hits.append((f, per_entry))


# -------------------------------------------------------------- checks ----

def arithmetic(c: _Ctx):
    for e in c.entries:
        if e.hours is None or e.rate is None:
            continue
        expected = round(e.hours * e.rate, 2)
        if abs(expected - e.amount) > max(0.02, 0.005 * expected):
            over = max(0.0, e.amount - expected)
            c.add(Category.arithmetic, "high" if over else "low", f"{e.id}: amount does not equal time x rate",
                  f"{e.hours:g} h at {e.rate:,.2f} is {expected:,.2f}, but the bill charges {e.amount:,.2f}.",
                  "A bill must add up.", {e.id: (_money(over), 0.0)})
    for inv in c.bc.invoices:
        if inv.stated_subtotal is None and inv.stated_total is None:
            continue
        lines = round(sum(e.amount for e in inv.entries), 2)
        if inv.stated_subtotal is not None:
            stated, label = inv.stated_subtotal, "subtotal"
        else:
            tax = inv.stated_tax if inv.stated_tax is not None else (
                round(lines * c.bc.engagement.tax_rate, 2) if c.bc.engagement.tax_rate else 0.0)
            stated, lines, label = inv.stated_total, round(lines + tax, 2), "total"
        if abs(stated - lines) > 0.05:
            c.n += 1
            c.hits.append((Finding(
                id=f"F{c.n}", category=Category.invoice_total, severity="high" if stated > lines else "low",
                title=f"Invoice {inv.number or inv.id}: stated {label} does not match its lines",
                explanation=f"The lines add up to {lines:,.2f} but the invoice states {stated:,.2f}.",
                likely_overcharge=_money(max(0.0, stated - lines)), basis="A bill must add up."), {}))


def rates(c: _Ctx):
    by_tk: dict[str, list[Entry]] = defaultdict(list)
    for e in c.time:
        t = c.timekeeper(e)
        if e.rate is not None:
            by_tk[e.timekeeper.lower()].append(e)
        if t and t.agreed_rate and e.rate and e.rate > t.agreed_rate + 0.01:
            over = (e.rate - t.agreed_rate) * e.hours
            c.add(Category.rate_mismatch, "high", f"{e.id}: rate above the agreed rate",
                  f"{e.timekeeper} is billed at {e.rate:,.2f}/h; the agreed rate is {t.agreed_rate:,.2f}/h.",
                  "The firm may only charge the rates in the costs agreement unless it notified a change.",
                  {e.id: (_money(over), 0.0)})
    for name, es in by_tk.items():
        es = sorted([e for e in es if e.date], key=lambda e: e.date)
        if len({e.rate for e in es}) > 1 and es and not (c.timekeeper(es[0]) and c.timekeeper(es[0]).agreed_rate):
            first = es[0].rate
            raised = [e for e in es if e.rate > first]
            if raised:
                c.add(Category.rate_increase, "medium", f"Rate for {es[0].timekeeper} went up during the matter",
                      f"Billed at {first:,.2f}/h at first and up to {max(e.rate for e in es):,.2f}/h later.",
                      "A rate increase normally needs written notice to the client in advance.",
                      {e.id: (0.0, _money((e.rate - first) * e.hours)) for e in raised})


def duplicates(c: _Ctx):
    seen: dict[tuple, Entry] = {}
    flagged: set[str] = set()
    for e in c.entries:
        key = (e.date, (e.timekeeper or "").lower(), _norm(e.description), e.hours, round(e.amount, 2))
        if e.redacted or not _norm(e.description):
            continue
        if key in seen:
            first = seen[key]
            where = "on another invoice" if first.invoice_id != e.invoice_id else "on the same invoice"
            c.add(Category.duplicate, "high", f"{e.id} repeats {first.id}",
                  f"Two entries {where} have the same date, person, description and amount.",
                  "Billing the same work twice (ABA Formal Op. 93-379; fair and reasonable costs rules everywhere).",
                  {e.id: (e.amount, 0.0)}, entries=[first, e])
            flagged.add(e.id)
        else:
            seen[key] = e
    same_day: dict[tuple, list[Entry]] = defaultdict(list)
    for e in c.time:
        if e.id not in flagged and not e.redacted:
            same_day[(e.date, (e.timekeeper or "").lower())].append(e)
    for es in same_day.values():
        for a, b in combinations(es, 2):
            if b.id in flagged or a.id in flagged:
                continue
            if _jaccard(a.description, b.description) >= 0.8 and len(_tokens(a.description)) >= 3:
                c.add(Category.duplicate, "medium", f"{b.id} may repeat {a.id}",
                      f"Two entries by {a.timekeeper} on {a.date} describe nearly the same work: "
                      f"\"{a.description}\" and \"{b.description}\".",
                      "Ask the firm whether this was one piece of work billed twice.",
                      {b.id: (0.0, b.amount)}, entries=[a, b])
                flagged.add(b.id)


def attendance(c: _Ctx):
    by_day: dict = defaultdict(list)
    for e in c.time:
        if e.date and not e.redacted and B.ATTENDANCE.search(e.description):
            by_day[e.date].append(e)
    done: set[str] = set()
    for day, es in by_day.items():
        for a, b in combinations(es, 2):
            if a.timekeeper.lower() == b.timekeeper.lower() or b.id in done:
                continue
            if _jaccard(a.description, b.description) < 0.45:
                continue
            internal = B.classify(a.description) == "internal_conference" or B.classify(b.description) == "internal_conference"
            cheaper = min((a, b), key=lambda e: e.amount)
            if internal:
                c.add(Category.internal_conference, "low",
                      f"{a.id} and {b.id}: two lawyers billing the same internal discussion",
                      f"{a.timekeeper} and {b.timekeeper} both charged for what looks like the same internal "
                      f"discussion on {day}.",
                      "Time lawyers spend talking to each other is often partly overhead; clients should not pay "
                      "twice for one conversation without good reason.", {cheaper.id: (0.0, cheaper.amount)},
                      entries=[a, b])
            else:
                c.add(Category.multiple_attendance, "medium",
                      f"{a.id} and {b.id}: more than one lawyer at the same event",
                      f"{a.timekeeper} and {b.timekeeper} both charged for attending what looks like the same "
                      f"meeting, call or hearing on {day}.",
                      "A client should pay for a second lawyer only if their attendance was reasonably necessary.",
                      {cheaper.id: (0.0, cheaper.amount)}, entries=[a, b])
            done.add(cheaper.id)


def block_billing(c: _Ctx):
    for e in c.time:
        if e.redacted:
            continue
        parts = [p for p in re.split(r";|\n| / |\s-\s|\.\s+(?=[A-Z])", e.description) if len(p.strip()) > 3]
        if len(parts) >= 3 and e.hours >= 1.0 or len(parts) == 2 and e.hours >= 3.0:
            c.add(Category.block_billing, "medium", f"{e.id}: several tasks lumped into one time entry",
                  f"{len(parts)} tasks share one {e.hours:g} h entry, so the time on each cannot be checked.",
                  "Block billing hides how long each task took; reviewing courts reduce it when tied to the "
                  "affected entries (Welch v MetLife, 9th Cir. 2007). Ask for a breakdown.",
                  {e.id: (0.0, _money(e.amount * 0.2))})


def units(c: _Ctx):
    inc = c.bc.engagement.billing_increment_minutes or 6
    inc_h = inc / 60
    off_grid = [e for e in c.time if abs(e.hours / inc_h - round(e.hours / inc_h)) > 1e-6]
    if off_grid:
        c.add(Category.unit_inflation, "low", f"{len(off_grid)} entries are not in the agreed {inc}-minute units",
              f"The costs agreement uses {inc}-minute units, but these entries are not multiples of that.",
              "Time should be recorded in the agreed units.", {}, entries=off_grid)
    if inc < 15 and len(c.time) >= 8:
        quarter = [e for e in c.time if abs(e.hours * 4 - round(e.hours * 4)) < 1e-6]
        if len(quarter) / len(c.time) >= 0.8:
            short = [e for e in c.time if e.hours <= 0.25 + 1e-9 and B.classify(e.description) in ("email_short", "phone_short")]
            c.add(Category.unit_inflation, "medium", "Time looks billed in 15-minute blocks",
                  f"{len(quarter)} of {len(c.time)} time entries are multiples of 15 minutes, although the agreement "
                  f"uses {inc}-minute units.",
                  "Quarter-hour minimums on short tasks inflate bills; reviewing courts have cut such time "
                  "(Welch v MetLife, 9th Cir. 2007).",
                  {e.id: (0.0, _money(max(0.0, e.hours - inc_h) * (e.rate or 0))) for e in short} or {},
                  entries=quarter)
    for e in c.time:
        task = B.classify(e.description)
        if task in ("email_short", "phone_short") and e.hours >= 0.3 and not e.redacted:
            high = B.reasonable_range(task, c.complexity)[1]
            if e.hours > high * 1.5:
                c.add(Category.unit_inflation, "low", f"{e.id}: long charge for a short email or call",
                      f"\"{e.description}\" is billed at {e.hours:g} h; a task like this usually takes about "
                      f"{high:.1f} h or less.", "Short tasks should be billed at the time they actually took.",
                      {e.id: (0.0, _money((e.hours - high) * (e.rate or 0)))}, source="benchmark")
    if len(c.time) >= 10:
        round_ = [e for e in c.time if abs(e.hours * 2 - round(e.hours * 2)) < 1e-6 and e.hours >= 0.5]
        if len(round_) / len(c.time) >= 0.8:
            c.add(Category.rounding_pattern, "low", "Time looks estimated rather than recorded",
                  f"{len(round_)} of {len(c.time)} entries are whole or half hours.",
                  "Contemporaneous time records rarely fall on whole and half hours this often. Ask how time was "
                  "recorded.", {}, entries=round_)


def daily_hours(c: _Ctx):
    days: dict = defaultdict(list)
    for e in c.time:
        if e.date:
            days[(e.date, e.timekeeper.lower())].append(e)
    for (d, _), es in days.items():
        total = sum(e.hours for e in es)
        if total > 24:
            sev, msg = "high", "more hours than there are in a day"
        elif total > 12:
            sev, msg = "medium", "an unusually long day on one matter"
        else:
            continue
        rate = max((e.rate or 0) for e in es)
        impossible = max(0.0, total - 24)
        unusual = min(total, 24) - 12
        c.add(Category.excessive_daily_hours, sev, f"{es[0].timekeeper} billed {total:g} h on {d}",
              f"That is {msg}. Ask to see the time records for that day.",
              "A lawyer may not bill more time than was actually worked (ABA Formal Op. 93-379).",
              {es[-1].id: (_money(impossible * rate), _money(unusual * rate))}, entries=es)


def narrative(c: _Ctx):
    for e in c.entries:
        if e.redacted:
            continue
        d = e.description or ""
        role = c.role(e)
        if e.kind == "disbursement":
            if B.OVERHEAD_DISB.search(d):
                c.add(Category.overhead_disbursement, "medium", f"{e.id}: office overhead charged as an expense",
                      f"\"{d}\" looks like a general office cost rather than an out-of-pocket expense for this matter.",
                      "Overhead is part of the hourly rate; only matter-specific expenses are recoverable unless "
                      "the costs agreement says otherwise.", {e.id: (0.0, e.amount)})
            continue
        if B.BILLING.search(d):
            c.add(Category.billing_for_billing, "medium", f"{e.id}: time spent on the firm's own invoice",
                  f"\"{d}\"", "Preparing or explaining the firm's own bill is normally overhead, not chargeable work.",
                  {e.id: (e.amount, 0.0)})
        elif B.OVERHEAD.search(d):
            c.add(Category.clerical_work, "medium", f"{e.id}: clerical work charged as legal work",
                  f"\"{d}\" is administrative work" + (f" billed by a {role.replace('_', ' ')}." if role else "."),
                  "Secretarial and clerical tasks are office overhead (Ontario: overhead is not compensable; "
                  "ABA Formal Op. 93-379).", {e.id: (e.amount, 0.0)})
        elif B.CLERK_RATE.search(d) and role and B.ROLE_RANK.get(role, 3) >= 2:
            c.add(Category.clerical_work, "low", f"{e.id}: filing or service work at a lawyer's rate",
                  f"\"{d}\" is usually done by a clerk or paralegal, but was billed by a {role.replace('_', ' ')}.",
                  "Work should be billed at the rate of the most junior person who could properly do it.",
                  {e.id: (0.0, _money(e.amount * 0.5))})
        if B.VAGUE.search(d) or (e.kind == "time" and len(_tokens(d)) <= 2):
            c.add(Category.vague_description, "medium" if (e.hours or 0) >= 0.5 else "low",
                  f"{e.id}: description too vague to check", f"\"{d or '(blank)'}\" does not say what was done.",
                  "A client is entitled to enough detail to understand each charge (itemised bills).",
                  {e.id: (0.0, e.amount if (e.hours or 0) >= 0.5 else 0.0)})
        if B.READING_IN.search(d):
            c.add(Category.training_or_reading_in, "medium", f"{e.id}: getting a lawyer up to speed",
                  f"\"{d}\" looks like training or reading in, often because staff changed.",
                  "Clients should not pay for a firm's staff changes or a lawyer learning basic law.",
                  {e.id: (0.0, e.amount)})


def scope(c: _Ctx):
    eng = c.bc.engagement
    for inv in c.bc.invoices:
        for e in inv.entries:
            if not e.date:
                continue
            before = eng.start_date and e.date < eng.start_date
            after = eng.end_date and e.date > eng.end_date
            outside = (inv.period_start and e.date < inv.period_start) or (inv.period_end and e.date > inv.period_end)
            if before or after:
                c.add(Category.outside_engagement, "medium", f"{e.id}: dated outside the engagement",
                      f"Work dated {e.date} falls outside the engagement period.",
                      "Work before the retainer or after it ended needs a separate basis to be charged.",
                      {e.id: (0.0, e.amount)})
            elif outside:
                c.add(Category.outside_engagement, "low", f"{e.id}: dated outside the invoice period",
                      f"Work dated {e.date} is outside the period this invoice covers.",
                      "Check it was not billed on an earlier invoice too.", {}, entries=[e])


def estimate(c: _Ctx):
    eng = c.bc.engagement
    est = eng.estimate_revised or eng.estimate_total
    billed = sum(e.amount for e in c.entries)
    if eng.fixed_fee and billed > eng.fixed_fee + 0.01:
        c.n += 1
        c.hits.append((Finding(id=f"F{c.n}", category=Category.estimate_overrun, severity="high",
                               title="Bills exceed the agreed fixed fee",
                               explanation=f"Billed {billed:,.2f} against a fixed fee of {eng.fixed_fee:,.2f}.",
                               amount_billed=_money(billed), queried=_money(billed - eng.fixed_fee),
                               basis="A fixed fee caps what the firm may charge for the agreed scope."), {}))
    elif est and billed > est * 1.1:
        c.n += 1
        c.hits.append((Finding(
            id=f"F{c.n}", category=Category.estimate_overrun, severity="medium",
            title=f"Bills are {billed / est - 1:.0%} over the estimate",
            explanation=f"Billed {billed:,.2f} against an estimate of {est:,.2f}. Ask when the firm told you the "
                        f"estimate had changed and why.",
            amount_billed=_money(billed), queried=0.0,
            basis="Firms must update cost disclosure when the estimate changes significantly (AU Uniform Law s 175); "
                  "in the EU an hourly-rate term without a usable estimate may not be transparent (C-395/21)."), {}))


def redactions(c: _Ctx):
    red = [e for e in c.entries if e.redacted]
    if red:
        c.add(Category.redacted, "info", f"{len(red)} entries were redacted by you",
              "You hid the narrative of these entries to protect privilege, so only their arithmetic, rates and "
              "hours were checked.", "", {}, entries=red)


CHECKS = (arithmetic, rates, duplicates, attendance, block_billing, units, daily_hours, narrative, scope,
          estimate, redactions)


def run(bc: BillCheck, complexity: int) -> list[Hit]:
    c = _Ctx(bc, complexity)
    for check in CHECKS:
        check(c)
    return c.hits


def benchmark_time(bc: BillCheck, complexity: int, start_n: int, skip: set[str]) -> list[Hit]:
    """Rules-only mode: compare each entry with the starting time ranges."""
    c = _Ctx(bc, complexity)
    c.n = start_n
    for e in c.time:
        if e.redacted or e.id in skip:
            continue
        task = B.classify(e.description)
        rng = B.reasonable_range(task, complexity)
        if not rng or task in ("email_short", "phone_short") or not rng[1]:
            continue
        if e.hours > rng[1] * 1.5:
            c.add(Category.excessive_time, "low", f"{e.id}: more time than this task usually takes",
                  f"\"{e.description}\" ({B.BY_KEY[task].label.lower()}) is billed at {e.hours:g} h; at this "
                  f"matter's complexity it usually takes about {rng[0]:.1f}-{rng[1]:.1f} h.",
                  "Starting benchmark, not a published scale: ask the firm why it took longer.",
                  {e.id: (0.0, _money((e.hours - rng[1]) * (e.rate or 0)))}, source="benchmark")
    return c.hits
