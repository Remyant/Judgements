"""Turn an uploaded bill into entries.

Structured formats are parsed here without AI, so the numbers on the report come
straight from the bill: CSV exports from practice-management systems, and LEDES
1998B (the e-billing standard most US and many Canadian/Australian corporate
clients receive). Free-text and PDF bills go through the AI extractor in
pipeline.extract_invoice.
"""
from __future__ import annotations

import csv
import io
import re
from datetime import date, datetime

from .models import Entry, Invoice

ROLE_ALIASES = {
    "partner": "partner", "pt": "partner", "principal": "partner", "director": "partner", "shareholder": "partner",
    "special counsel": "special_counsel", "of counsel": "special_counsel", "oc": "special_counsel", "counsel": "special_counsel",
    "senior associate": "senior_associate", "sa": "senior_associate",
    "associate": "associate", "as": "associate", "solicitor": "associate", "lawyer": "associate", "attorney": "associate",
    "junior": "junior_lawyer", "graduate": "junior_lawyer", "junior lawyer": "junior_lawyer", "law graduate": "junior_lawyer",
    "paralegal": "paralegal", "pl": "paralegal", "legal assistant": "paralegal", "la": "paralegal",
    "clerk": "law_clerk", "law clerk": "law_clerk", "secretary": "secretary", "barrister": "barrister",
}


def role_of(text: str | None) -> str | None:
    if not text:
        return None
    t = text.strip().lower()
    return ROLE_ALIASES.get(t) or next((v for k, v in ROLE_ALIASES.items() if len(k) > 3 and k in t), "other")


def parse_date(text: str | None, day_first: bool = True) -> date | None:
    if not text or not text.strip():
        return None
    t = text.strip()
    fmts = ["%Y-%m-%d", "%Y%m%d", "%d %b %Y", "%d %B %Y", "%b %d, %Y", "%B %d, %Y"]
    fmts += (["%d/%m/%Y", "%d/%m/%y", "%m/%d/%Y", "%m/%d/%y", "%d.%m.%Y"] if day_first
             else ["%m/%d/%Y", "%m/%d/%y", "%d/%m/%Y", "%d/%m/%y", "%d.%m.%Y"])
    for f in fmts:
        try:
            return datetime.strptime(t, f).date()
        except ValueError:
            continue
    return None


def money(text: str | None) -> float | None:
    if text is None:
        return None
    t = re.sub(r"[^\d.\-()]", "", str(text))
    if not t:
        return None
    neg = t.startswith("(") and t.endswith(")")
    try:
        v = float(t.strip("()"))
    except ValueError:
        return None
    return -v if neg else v


def day_first_for(jurisdiction: str) -> bool:
    return not jurisdiction.upper().startswith("US")


# ------------------------------------------------------------- CSV ----

COLS = {
    "date": ["date", "work date", "entry date", "service date", "day"],
    "timekeeper": ["timekeeper", "fee earner", "lawyer", "attorney", "name", "staff", "user", "initials", "by"],
    "role": ["role", "position", "title", "level", "classification", "grade"],
    "description": ["description", "narrative", "details", "work done", "activity", "task", "service"],
    "hours": ["hours", "time", "hrs", "duration"],
    "units": ["units", "6 min units", "units (6 min)"],
    "minutes": ["minutes", "mins"],
    "rate": ["rate", "hourly rate", "unit cost", "price"],
    "amount": ["amount", "total", "value", "fee", "fees", "charge", "line total", "amount (ex gst)", "amount ex gst"],
    "kind": ["type", "kind", "fee/expense", "category"],
    "task_code": ["task code", "utbms", "code"],
}


def _colmap(header: list[str]) -> dict[str, int]:
    norm = [h.strip().lower() for h in header]
    out: dict[str, int] = {}
    for key, aliases in COLS.items():
        for a in aliases:
            if a in norm and norm.index(a) not in out.values():
                out[key] = norm.index(a)
                break
    return out


def parse_csv(text: str, start_id: int, jurisdiction: str, unit_minutes: int = 6) -> Invoice:
    rows = list(csv.reader(io.StringIO(text.strip())))
    if not rows:
        raise ValueError("Empty CSV")
    cm = _colmap(rows[0])
    if "description" not in cm or not ({"amount", "hours", "units", "minutes"} & cm.keys()):
        raise ValueError("CSV needs a description column and an amount, hours, units or minutes column")
    dfirst = day_first_for(jurisdiction)
    inv = Invoice(source_format="csv")
    n = start_id
    for row in rows[1:]:
        if not any(c.strip() for c in row):
            continue
        get = lambda k: row[cm[k]] if k in cm and cm[k] < len(row) else None  # noqa: E731
        hours = money(get("hours"))
        if hours is None and get("units") is not None:
            u = money(get("units"))
            hours = None if u is None else round(u * unit_minutes / 60, 4)
        if hours is None and get("minutes") is not None:
            m = money(get("minutes"))
            hours = None if m is None else round(m / 60, 4)
        rate, amount = money(get("rate")), money(get("amount"))
        if amount is None and hours is not None and rate is not None:
            amount = round(hours * rate, 2)
        kind_txt = (get("kind") or "").strip().lower()
        kind = ("disbursement" if kind_txt[:1] in ("e", "d") or "disb" in kind_txt or "expense" in kind_txt
                else "fixed" if "fixed" in kind_txt else "time" if hours is not None else "disbursement")
        inv.entries.append(Entry(
            id=f"E{n}", invoice_id=inv.id, date=parse_date(get("date"), dfirst),
            timekeeper=(get("timekeeper") or "").strip(), role=role_of(get("role")),
            description=(get("description") or "").strip(), kind=kind, hours=hours, rate=rate,
            amount=amount or 0.0, task_code=(get("task_code") or None)))
        n += 1
    return inv


# ----------------------------------------------------- LEDES 1998B ----

LEDES_ROLE = {"PT": "partner", "OC": "special_counsel", "AS": "associate", "LA": "paralegal",
              "PL": "paralegal", "OT": "other"}


def parse_ledes(text: str, start_id: int) -> Invoice:
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    if not lines or not lines[0].upper().startswith("LEDES1998B"):
        raise ValueError("Not a LEDES 1998B file (first line must be LEDES1998B[])")
    header = [h.strip().upper() for h in lines[1].rstrip("[]").split("|")]
    inv = Invoice(source_format="ledes1998b")
    n = start_id
    for ln in lines[2:]:
        vals = ln.rstrip("[]").split("|")
        f = dict(zip(header, vals))
        if inv.number is None:
            inv.number = f.get("INVOICE_NUMBER") or None
            inv.issued_on = parse_date(f.get("INVOICE_DATE"))
            inv.period_start = parse_date(f.get("BILLING_START_DATE"))
            inv.period_end = parse_date(f.get("BILLING_END_DATE"))
            inv.stated_total = money(f.get("INVOICE_TOTAL"))
        typ = (f.get("EXP/FEE/INV_ADJ_TYPE") or "F").upper()
        if typ.startswith("I"):      # invoice-level adjustment, not a line of work
            continue
        units = money(f.get("LINE_ITEM_NUMBER_OF_UNITS"))
        cost = money(f.get("LINE_ITEM_UNIT_COST"))
        total = money(f.get("LINE_ITEM_TOTAL")) or 0.0
        is_fee = typ == "F"
        inv.entries.append(Entry(
            id=f"E{n}", invoice_id=inv.id, date=parse_date(f.get("LINE_ITEM_DATE")),
            timekeeper=(f.get("TIMEKEEPER_NAME") or f.get("TIMEKEEPER_ID") or "").strip(),
            role=LEDES_ROLE.get((f.get("TIMEKEEPER_CLASSIFICATION") or "").upper()) if is_fee else None,
            description=(f.get("LINE_ITEM_DESCRIPTION") or "").strip(),
            kind="time" if is_fee else "disbursement",
            hours=units if is_fee else None, rate=cost if is_fee else None, amount=total,
            task_code=(f.get("LINE_ITEM_TASK_CODE") or f.get("LINE_ITEM_EXPENSE_CODE") or None)))
        n += 1
    return inv
