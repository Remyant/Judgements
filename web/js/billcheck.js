// Lawyer bill check: the client side of services/billcheck.
// `api` is the adapter the UI calls. Today it is a local DEMO that runs a
// subset of the rules in the browser. The live service (services/billcheck,
// port 8200) needs a bearer token, so production calls go through the
// website's own server: set BILLCHECK_BASE to that proxy and use httpApi.

export const MATTER_TYPES = [['litigation','Court case or dispute'],['family','Family law'],['criminal','Criminal'],['employment','Employment'],['commercial','Business or commercial'],['property','Property'],['conveyancing','Buying or selling property'],['wills_estates','Wills and estates'],['immigration','Immigration'],['personal_injury','Personal injury'],['insolvency','Insolvency'],['intellectual_property','Intellectual property'],['regulatory','Regulatory'],['other','Other']];
export const ROLES = [['partner','Partner'],['special_counsel','Special counsel'],['senior_associate','Senior associate'],['associate','Associate'],['junior_lawyer','Junior lawyer'],['paralegal','Paralegal'],['law_clerk','Law clerk'],['secretary','Secretary'],['barrister','Barrister'],['other','Other']];
export const JURISDICTIONS = [['AU-NSW','New South Wales'],['AU-VIC','Victoria'],['AU-QLD','Queensland'],['AU-WA','Western Australia'],['AU-SA','South Australia'],['NZ','New Zealand'],['CA-ON','Ontario'],['CA-BC','British Columbia'],['US-CA','California'],['US-NY','New York'],['US-TX','Texas'],['EU-DE','Germany'],['EU-FR','France'],['EU-IE','Ireland']];
export const CATEGORY_LABEL = {arithmetic:'Amount does not add up',invoice_total:'Invoice total does not add up',rate_mismatch:'Rate above the agreed rate',rate_increase:'Rate rise not notified',duplicate:'Possible double billing',multiple_attendance:'More than one lawyer attending',internal_conference:'Lawyers conferring with each other',block_billing:'Several tasks in one entry',unit_inflation:'Time not in the agreed unit',rounding_pattern:'Time looks estimated',excessive_daily_hours:'Very long day',clerical_work:'Clerical work at a lawyer rate',overhead_disbursement:'Office overhead charged',billing_for_billing:'Time spent on the bill itself',vague_description:'Description too vague to check',training_or_reading_in:'Training or reading in',outside_engagement:'Outside the agreed work',estimate_overrun:'Over the estimate',excessive_time:'More time than the task needs',unnecessary_work:'Work that may not have been needed',seniority_mismatch:'Senior rate for junior work',redacted:'Redacted by you'};

export const SAMPLE = {
  client_name: 'Sam Client',
  matter: { title: 'Recovery of unpaid invoices from a former customer', description: 'A small business is owed AUD 60,000 by a former customer. The firm was engaged to send a letter of demand and, if unpaid, start proceedings in the NSW District Court. A defence was filed disputing the quality of the goods.', matter_type: 'litigation', jurisdiction: 'AU-NSW', law_firm: 'Example Lawyers', amount_at_stake: 60000, currency: 'AUD', outcome: 'Proceedings on foot; no hearing yet', urgency: 'normal' },
  engagement: { timekeepers: [{ name: 'Jane Smith', initials: 'JS', role: 'partner', agreed_rate: 650 }, { name: 'Tom Lee', initials: 'TL', role: 'senior_associate', agreed_rate: 450 }, { name: 'Amy Wu', initials: 'AW', role: 'paralegal', agreed_rate: 180 }], billing_increment_minutes: 6, estimate_total: 15000, fixed_fee: null, start_date: '2026-02-01', end_date: null, tax_rate: 0.1 },
};
export const SAMPLE_CSV = "Date,Fee earner,Role,Description,Hours,Rate,Amount\n03/02/2026,Jane Smith,Partner,Initial conference with client re debt claim,1.5,650,975.00\n03/02/2026,Tom Lee,Senior Associate,Attend initial conference with client re debt claim,1.5,450,675.00\n04/02/2026,Tom Lee,Senior Associate,Review contract and invoices; research limitation period; draft letter of demand; email client,4.0,450,1800.00\n05/02/2026,Tom Lee,Senior Associate,Email to client,0.5,450,225.00\n05/02/2026,Amy Wu,Paralegal,Photocopy and scan documents for file,1.0,180,180.00\n06/02/2026,Jane Smith,Partner,Review file,2.0,650,1300.00\n10/02/2026,Tom Lee,Senior Associate,Draft statement of claim,6.0,450,2700.00\n10/02/2026,Tom Lee,Senior Associate,Draft statement of claim,6.0,450,2700.00\n11/02/2026,Jane Smith,Partner,Settle statement of claim,1.0,700,700.00\n12/02/2026,Tom Lee,Senior Associate,File statement of claim with the court registry,0.5,450,225.00\n13/02/2026,Jane Smith,Partner,Prepare invoice and discuss account with accounts team,0.5,650,325.00\n14/02/2026,Tom Lee,Senior Associate,Telephone call with client about defence,0.25,450,112.50\n20/02/2026,Ned Brown,Junior lawyer,Reading in to file following handover,3.0,300,900.00\n21/02/2026,Tom Lee,Senior Associate,Legal research,8.0,450,3600.00\n21/02/2026,Tom Lee,Senior Associate,Draft affidavit of client,6.0,450,2700.00\n25/02/2026,Jane Smith,Partner,Conference with TL re strategy,0.5,650,325.00\n25/02/2026,Tom Lee,Senior Associate,Conference with JS re strategy,0.5,450,225.00\n26/02/2026,,,Office sundries,,,150.00\n26/02/2026,,,Court filing fee,,,1000.00\n27/02/2026,Tom Lee,Senior Associate,Letter to defendant's solicitors re discovery,0.4,450,280.00";
const AU_NSW_REMEDY = {"jurisdiction": "AU-NSW", "regime": "Legal Profession Uniform Law (NSW, Victoria and WA)", "fairness_test": "Legal costs must be proportionately and reasonably incurred, and proportionate and reasonable in amount (s 172). Relevant matters include the lawyer's skill, experience and seniority, the complexity, novelty or difficulty of the issues, the labour and responsibility involved, urgency, time spent, the quality of the work, and the retainer and the client's instructions. The firm must disclose its basis of charging and an estimate of total costs, and update it if it changes significantly (ss 174-175).", "steps": ["Ask the firm in writing for an itemised bill if you got a lump-sum bill (Uniform Law s 187).", "Raise the possible discrepancies in this report with the firm and ask for a written explanation or reduction.", "If unresolved, lodge a costs dispute with the local regulator (NSW Office of the Legal Services Commissioner, Victorian Legal Services Board + Commissioner, or WA Legal Practice Board) for an informal resolution.", "Or apply to the court's costs assessment service (in NSW, the Supreme Court) for a binding costs assessment.", "If an assessment cuts the bill by 15% or more, the firm usually pays the costs of the assessment (s 204)."], "deadlines": ["Costs dispute with the regulator: generally within 60 days after the costs become payable.", "Costs assessment: within 12 months after the bill was given or payment was requested (s 198); later only if the tribunal finds it just and fair."], "sources": ["https://www.lawsociety.com.au/sites/default/files/2019-04/COSTS_CH04_170419_v2.pdf", "https://www.olsc.nsw.gov.au/", "https://supremecourt.nsw.gov.au/practice-procedure/costs/faqs-assessment.html"], "verify_note": "Summary only, researched December 2026. Have a costs lawyer confirm it before you rely on a deadline."};
const GENERIC_REMEDY = { jurisdiction: '', regime: 'Local rules on legal costs', fairness_test: 'Legal fees must generally be fair and reasonable, and match what you agreed with the firm.', steps: ['Ask the firm in writing for an itemised bill and its time records.', 'Raise the possible discrepancies in this report and ask for a written explanation or reduction.', 'If unresolved, contact the regulator or the costs dispute service where you live.'], deadlines: ['Time limits to challenge a bill are often short. Check them with a costs lawyer straight away.'], sources: [], verify_note: 'Preview text. The live service gives the rules and deadlines for your region.' };
const LIMITATIONS = ['This is an automated review of the bills you uploaded, not legal advice and not a costs assessment. Only a court costs assessor, regulator or fee arbitrator can decide what you must pay.', 'Every item is a possible discrepancy or a question for the firm. Many have innocent explanations, and the firm should be given the chance to explain before you draw conclusions.', "We cannot see the firm's time records, its file, or work done for other clients, so we cannot confirm time was actually spent or not billed elsewhere.", 'This preview ran a subset of the quick-check rules in your browser. The live service runs every rule, and the full review also assesses complexity and the reasonable time for each entry.'];

const r2 = x => Math.round(x * 100) / 100;
const fmtNum = x => x.toLocaleString('en-AU', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/* ---------- parsing ---------- */
function splitCsv(line) {
  const out = []; let cur = '', q = false;
  for (let i = 0; i < line.length; i++) {
    const ch = line[i];
    if (q) { if (ch === '"' && line[i + 1] === '"') { cur += '"'; i++; } else if (ch === '"') q = false; else cur += ch; }
    else if (ch === '"') q = true; else if (ch === ',') { out.push(cur); cur = ''; } else cur += ch;
  }
  out.push(cur); return out.map(s => s.trim());
}
const num = s => { const n = parseFloat(String(s ?? '').replace(/[^0-9.\-]/g, '')); return Number.isFinite(n) ? n : null; };
function isoDate(s) {
  s = (s || '').trim(); let m;
  if ((m = s.match(/^(\d{4})-(\d{2})-(\d{2})/))) return m[0];
  if ((m = s.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/))) return `${m[3]}-${m[2].padStart(2, '0')}-${m[1].padStart(2, '0')}`;
  return s || null;
}
export function parseCsv(text) {
  const lines = text.replace(/\r/g, '').split('\n').filter(l => l.trim());
  if (lines.length < 2) throw new Error('The CSV has no entries');
  const head = splitCsv(lines[0]).map(h => h.toLowerCase());
  const col = (...names) => { for (const n of names) { const i = head.findIndex(h => h.includes(n)); if (i >= 0) return i; } return -1; };
  const c = { date: col('date'), who: col('fee earner', 'timekeeper', 'lawyer', 'name'), role: col('role'), desc: col('desc', 'narrative', 'task'), hours: col('hour', 'time', 'units'), rate: col('rate'), amount: col('amount', 'total', 'charge') };
  if (c.desc < 0 || c.amount < 0) throw new Error('The CSV needs Description and Amount columns');
  return lines.slice(1).map(l => {
    const v = splitCsv(l), g = i => (i >= 0 ? v[i] : '');
    const roleText = g(c.role).toLowerCase().replace(/\s+/g, '_');
    return { date: isoDate(g(c.date)), timekeeper: g(c.who), role: ROLES.some(([k]) => k === roleText) ? roleText : null, description: g(c.desc), kind: num(g(c.hours)) ? 'time' : 'disbursement', hours: num(g(c.hours)), rate: num(g(c.rate)), amount: num(g(c.amount)), redacted: false };
  });
}

/* ---------- quick-check rules (subset, demo only) ---------- */
const VAGUE = /^(review(ed)? (file|documents?)|legal research|research|attend(ance)?s?|emails?( to client)?|correspondence|file (review|work)|work on (file|matter)|preparation|phone call|telephone call|letter)$/i;
export function quickCheck(bc) {
  const E = bc.invoices.flatMap(i => i.entries), F = [], cur = bc.matter.currency || 'AUD';
  const tk = n => bc.engagement.timekeepers.find(t => t.name.toLowerCase() === (n || '').toLowerCase());
  const add = (category, severity, title, explanation, ids, likely, queried, basis) =>
    F.push({ id: 'F' + (F.length + 1), category, severity, title, explanation, entry_ids: ids, amount_billed: r2(ids.reduce((s, id) => s + (E.find(e => e.id === id)?.amount || 0), 0)), likely_overcharge: r2(likely), queried: r2(queried), basis, source: 'rules' });
  const seen = new Map();
  for (const e of E) {
    if (e.hours && e.rate && e.amount != null && Math.abs(e.hours * e.rate - e.amount) > 0.01)
      add('arithmetic', 'high', `${e.id}: amount does not equal time x rate`, `${e.hours} h at ${fmtNum(e.rate)} is ${fmtNum(e.hours * e.rate)}, but the bill charges ${fmtNum(e.amount)}.`, [e.id], Math.max(0, e.amount - e.hours * e.rate), 0, 'A bill must add up.');
    const t = tk(e.timekeeper);
    if (t?.agreed_rate && e.rate && e.rate > t.agreed_rate)
      add('rate_mismatch', 'high', `${e.id}: rate above the agreed rate`, `${t.name} is billed at ${fmtNum(e.rate)}/h; the agreed rate is ${fmtNum(t.agreed_rate)}/h.`, [e.id], (e.rate - t.agreed_rate) * (e.hours || 0), 0, 'The firm may only charge the agreed rates unless it notified a change.');
    const key = [e.date, e.timekeeper, e.redacted ? e.id : e.description.toLowerCase(), e.amount].join('|');
    if (seen.has(key)) add('duplicate', 'high', `${e.id} repeats ${seen.get(key)}`, 'Two entries have the same date, person, description and amount.', [seen.get(key), e.id], e.amount || 0, 0, 'Billing the same work twice is not allowed.');
    else seen.set(key, e.id);
    if (e.redacted) continue;
    if (e.kind === 'time' && VAGUE.test(e.description.trim()) && (e.amount || 0) > 0)
      add('vague_description', 'medium', `${e.id}: description too vague to check`, `"${e.description}" does not say what was done.`, [e.id], 0, e.amount, 'A client is entitled to enough detail to understand each charge.');
    if (/\b(invoice|account|billing)\b/i.test(e.description))
      add('billing_for_billing', 'medium', `${e.id}: time spent on the firm's own invoice`, `"${e.description}"`, [e.id], e.amount || 0, 0, "Preparing or explaining the firm's own bill is normally overhead, not chargeable work.");
    const inc = bc.engagement.billing_increment_minutes || 6;
    if (e.hours && Math.abs((e.hours * 60) / inc - Math.round((e.hours * 60) / inc)) > 1e-6)
      add('unit_inflation', 'low', `${e.id}: time not in ${inc}-minute units`, `${e.hours} h is not a whole number of ${inc}-minute units.`, [e.id], 0, 0, 'Time should be recorded in the agreed unit.');
  }
  const days = {};
  for (const e of E) if (e.hours) (days[e.timekeeper + '|' + e.date] ||= []).push(e);
  for (const [k, list] of Object.entries(days)) {
    const h = list.reduce((s, e) => s + e.hours, 0);
    if (h > 10) { const [who, d] = k.split('|'); const rate = list[0].rate || 0;
      add('excessive_daily_hours', 'medium', `${who} billed ${h} h on ${d}`, 'That is an unusually long day on one matter. Ask to see the time records for that day.', list.map(e => e.id), 0, (h - 10) * rate, 'A lawyer may not bill more time than was actually worked.'); }
  }
  const billed = r2(E.reduce((s, e) => s + (e.amount || 0), 0));
  const est = bc.engagement.fixed_fee || bc.engagement.estimate_revised || bc.engagement.estimate_total;
  if (est && billed > est * 1.1)
    add('estimate_overrun', 'medium', 'Billed more than the estimate', `Billed ${fmtNum(billed)} against ${bc.engagement.fixed_fee ? 'a fixed fee' : 'an estimate'} of ${fmtNum(est)}.`, [], 0, 0, 'A firm must tell you when its estimate changes significantly.');
  // Per entry, take the largest amount any one finding puts on it.
  const entries = E.map(e => {
    const fs = F.filter(f => f.entry_ids.includes(e.id));
    const share = f => f.entry_ids.length ? 1 / f.entry_ids.length : 0;
    return { entry_id: e.id, billed: e.amount || 0, finding_ids: fs.map(f => f.id),
      likely_overcharge: r2(Math.min(e.amount || 0, Math.max(0, ...fs.map(f => f.category === 'duplicate' ? (f.entry_ids[1] === e.id ? f.likely_overcharge : 0) : f.likely_overcharge * share(f))))),
      queried: r2(Math.min(e.amount || 0, Math.max(0, ...fs.map(f => f.queried * share(f))))) };
  });
  const likely = r2(entries.reduce((s, x) => s + x.likely_overcharge, 0)), queried = r2(entries.reduce((s, x) => s + x.queried, 0));
  const hi = r2(billed - likely), lo = r2(Math.max(0, hi - queried));
  const order = { high: 0, medium: 1, low: 2, info: 3 };
  F.sort((a, b) => order[a.severity] - order[b.severity]);
  return {
    id: 'rpt_' + Math.random().toString(36).slice(2, 8), billcheck_id: bc.id, mode: 'rules', status: 'awaiting_costs_lawyer', currency: cur,
    headline: F.length ? `We found ${F.length} possible discrepanc${F.length === 1 ? 'y' : 'ies'} on bills totalling ${cur} ${fmtNum(billed)}. About ${cur} ${fmtNum(likely)} looks wrong on the face of the bills, and the firm should be asked to explain a further ${cur} ${fmtNum(queried)}. On this review, a fair total is likely between ${cur} ${fmtNum(lo)} and ${cur} ${fmtNum(hi)}.`
      : `We found no possible discrepancies in the quick check of bills totalling ${cur} ${fmtNum(billed)}.`,
    billed_total: billed, likely_overcharge: likely, queried, fair_range_low: lo, fair_range_high: hi, complexity: null,
    findings: F, entries, counts: F.reduce((o, f) => ((o[f.category] = (o[f.category] || 0) + 1), o), {}),
    remedy: bc.matter.jurisdiction === 'AU-NSW' ? AU_NSW_REMEDY : { ...GENERIC_REMEDY, jurisdiction: bc.matter.jurisdiction },
    limitations: LIMITATIONS, reviewer_note: null, model: null, created_at: new Date().toISOString(), demo: true,
  };
}

export function letter(bc, rpt) {
  const E = bc.invoices.flatMap(i => i.entries), cur = rpt.currency;
  const line = e => `   - ${e.date || ''}, ${e.timekeeper}, "${e.redacted ? '[redacted]' : e.description}", ${cur} ${fmtNum(e.amount || 0)}`;
  const items = rpt.findings.filter(f => f.severity !== 'info').map((f, i) => {
    const es = f.entry_ids.map(id => E.find(e => e.id === id)).filter(Boolean);
    return `${i + 1}. ${CATEGORY_LABEL[f.category] || f.title}. ${f.explanation}\n${es.slice(0, 3).map(line).join('\n')}${es.length > 3 ? `\n   - and ${es.length - 3} more entries` : ''}`;
  });
  return `Dear ${bc.matter.law_firm || 'Sir or Madam'},

Re: ${bc.matter.title}

Thank you for your work on this matter. I have reviewed your invoices and have some questions before I settle them. I would be grateful for a written response to each point below.

${items.join('\n')}

Please also provide:
- an itemised account showing, for each entry, who did the work, the time taken and the rate, if not already provided;
- the time records behind the entries listed above;
- copies of any updated costs disclosure or revised estimate you gave me.
${rpt.likely_overcharge ? `\nSome items appear to be charged in error, totalling about ${cur} ${fmtNum(rpt.likely_overcharge)}. Please confirm whether you will credit them.\n` : ''}
I would prefer to resolve these questions with you directly, and I look forward to your reply.

Yours sincerely,
${bc.client_name}`;
}

/* ---------- adapters ---------- */
const uid = p => p + Math.random().toString(36).slice(2, 9);
// Demo adapter: same method names and shapes as the HTTP API.
export const demoApi = {
  async create(input) { return { id: uid('bc_'), ...structuredClone(input), invoices: [], reports: [], created_at: new Date().toISOString() }; },
  async addInvoice(bc, inv) {
    let entries = inv.entries || (inv.csv ? parseCsv(inv.csv) : null);
    if (!entries) throw new Error('This preview reads CSV bills only. PDF, text and LEDES bills are read by the live service.');
    let n = bc.invoices.reduce((s, i) => s + i.entries.length, 0);
    entries = entries.map(e => ({ ...e, id: 'E' + ++n }));
    const out = { id: uid('inv_'), number: inv.number || null, issued_on: inv.issued_on || null, stated_total: inv.stated_total ?? null, source_format: inv.csv ? 'csv' : 'entries', entries, uploaded_at: new Date().toISOString() };
    bc.invoices.push(out); return out;
  },
  async patchEntry(bc, id, patch) {
    const e = bc.invoices.flatMap(i => i.entries).find(x => x.id === id);
    if (!e) throw new Error('Unknown entry');
    if (patch.redacted != null) e.redacted = patch.redacted;
    if (patch.description != null) e.description = patch.description;
    return e;
  },
  async estimate(bc) {
    const n = bc.invoices.reduce((s, i) => s + i.entries.length, 0);
    const cost = r2(0.4 + n * 0.03);
    return { compute_cost_usd: cost, fee_usd: r2(Math.max(5, cost * 3)), entries: n, demo: true };
  },
  async review(bc, mode) {
    if (mode === 'ai') throw new Error('The full review runs on the live service, which is not connected to this preview yet.');
    const r = quickCheck(bc); bc.reports.push(r); return r;
  },
  async release(bc, reviewer, note) {
    const r = bc.reports[bc.reports.length - 1];
    r.status = 'released'; r.reviewer_note = note || null; r.released_by = reviewer; return r;
  },
  async letter(bc) { return letter(bc, bc.reports[bc.reports.length - 1]); },
};

// HTTP adapter for the live service, via the website's server (which adds the token).
export function httpApi(base) {
  const call = async (method, path, body, text) => {
    const r = await fetch(base + path, { method, headers: body ? { 'Content-Type': 'application/json' } : {}, body: body ? JSON.stringify(body) : undefined, credentials: 'include' });
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || `Request failed (${r.status})`);
    return text ? r.text() : r.json();
  };
  return {
    create: input => call('POST', '/v1/billchecks', input),
    addInvoice: (bc, inv) => call('POST', `/v1/billchecks/${bc.id}/invoices`, inv),
    patchEntry: (bc, id, patch) => call('PATCH', `/v1/billchecks/${bc.id}/entries/${id}`, patch),
    estimate: (bc, pdfPages = 0) => call('POST', `/v1/billchecks/${bc.id}/estimate?pdf_pages=${pdfPages}`),
    review: (bc, mode) => call('POST', `/v1/billchecks/${bc.id}/review`, { mode }),
    report: bc => call('GET', `/v1/billchecks/${bc.id}/report`),
    letter: bc => call('GET', `/v1/billchecks/${bc.id}/letter`, null, true),
    // Release is done by a costs lawyer from an internal tool, never from the client's page.
  };
}
