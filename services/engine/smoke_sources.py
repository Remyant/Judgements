"""Live check of every configured legal database: python smoke_sources.py
Keyed sources are skipped unless their env var is set."""
from engine.sources import connectors as C

CHECKS = [(C.ECFR, "unfair trade practices", "US"), (C.CourtListener, "breach of contract consequential damages", "US"),
          (C.GovInfoUSCode, "arbitration agreement enforcement", "US"), (C.CanLII, "csc-scc/2008scc9", "CA"),
          (C.AUFederalRegister, "Competition and Consumer", "AU"), (C.NZLegislation, "consumer guarantees", "NZ"),
          (C.EURLexCellar, "unfair terms consumer contracts", "EU")]

for cls, q, j in CHECKS:
    s = cls()
    if not s.available():
        print(f"SKIP {s.info.name}: set {s.info.needs_key}")
        continue
    try:
        r = s.search(q, j, 3)
        print(f"OK   {s.info.name}: {len(r)} results, e.g. {r[0].title[:70] if r else '-'}")
    except Exception as e:
        print(f"FAIL {s.info.name}: {e}")
