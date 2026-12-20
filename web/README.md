# Judgingly website and dispute workflow

A static prototype: plain HTML, CSS and ES modules, no build step.

```
npm start   # serves on http://localhost:8080 (needs python3)
npm test    # runs the workflow tests in Node
```

## Files

| File | Role |
| --- | --- |
| `index.html`, `styles.css` | Front page, registration form, case workspace, privacy page |
| `js/app.js` | UI only: renders the workflow and turns clicks into workflow actions |
| `js/workflow.js` | The dispute state machine (no UI). Every rule of the process lives here |
| `js/fees.js` | Compute estimate, 200% margin, equal split |
| `js/config.js` | Placeholder rates, appeal limit, jurisdictions |
| `js/services.js` | Stub adapters for the work owned elsewhere (see below) |
| `js/billcheck.js` | Lawyer bill check: CSV parsing, a subset of the quick-check rules, letter text, demo and HTTP adapters for `services/billcheck` |
| `js/billcheck-ui.js`, `js/billcheck-config.js` | Bill check screens (privilege warning, matter and engagement, entries with redaction, quote, report after release); set `BILLCHECK_BASE` to the website server's proxy to use the live service |
| `test/workflow.test.mjs` | Full-flow tests: decline, top-up fee, 10 appeals, acceptance |

## The process

`invited → signing → documents → fee → evidence → (top-up fee) → deciding → decided → appeal → fee → evidence → … → final`

1. The claimant registers the dispute and accepts the privacy policy (including training use). Each other party is notified.
2. Each other party joins (accepting the same policy and giving their side) or declines. One decline ends the case; the claimant is told they may go to court.
3. When all have joined, the arbitration agreement is generated and every party e-signs it (typed name matching their registered name, an "agree to be bound" tick, time, and the SHA-256 of the agreement text).
4. All parties upload documents or written statements, then mark themselves done.
5. The engine's preliminary assessment runs (agreed points, disputed points, scope, information requests) and the fee is quoted: compute cost × 3, split equally (leftover cent to the claimant). Each party pays.
6. Last call for evidence. Any upload reopens the step for everyone. When all confirm "nothing further", any new material gets a top-up quote, then the decision is produced.
7. The decision has a summary, the decision itself and detailed reasons. Parties can accept it, or appeal with grounds plus at least one new document or statement. Each appeal reruns assessment → fee → evidence → decision. After 10 appeals the decision is final.

## Interfaces for the other workstreams

`js/services.js` holds stubs with the shapes the workflow expects:

- `analysis.assess(case)` → `{ agreed[], disputed[], scope, infoRequests[{partyId, text}], stub }`
- `analysis.decide(case, round)` → `{ summary, decision, reasons[{heading, text}], authorities[], stub }`
- `contracts.arbitrationAgreement(case)` → `{ title, version, text, stub }`
- `contracts.privacyPolicy()` → `{ version, sections[{heading, text}], stub }`
- `notifier.send(case, party, subject, body)` → message record (simulated)

The engine in `services/engine/` exposes `/v1` endpoints (`/cases`, `/documents`, `/analyse`, `/scope`, `/estimate`, `/decide`, `/appeal`). The next step is an HTTP adapter in `services.js` that maps these calls to those endpoints, with `/estimate` supplying the compute cost while the split and invoicing stay here.

## Not real yet

- State is kept in the browser (localStorage). There is no server, accounts or sign-in; a "Viewing as" switch lets one person play every party.
- Files are not stored: only their names, sizes, page counts and, for small text files, their text.
- Notifications are shown on screen, not sent.
- Payment is a button; no payment is taken.
- E-signature is a typed name with a fingerprint; production needs identity checks and a compliant e-signature provider.
- Fee rates in `config.js` are placeholders (AUD).
