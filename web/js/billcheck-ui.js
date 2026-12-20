// "Check a lawyer's bill" section. Renders into #bills-root and keeps its
// state in store.bill (persisted by app.js).
import { api, MATTER_TYPES, ROLES, JURISDICTIONS, CATEGORY_LABEL, SAMPLE, SAMPLE_CSV } from './billcheck-config.js';

const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const $ = id => document.getElementById(id);
const amt = (x, c) => `${c} ${Number(x || 0).toLocaleString('en-AU', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const opts = (list, v) => list.map(([k, l]) => `<option value="${esc(k)}"${k === v ? ' selected' : ''}>${esc(l)}</option>`).join('');

export function mountBills(store, save) {
  const root = $('bills-root');
  const B = () => (store.bill ||= { ack: { client: false, privilege: false }, form: blankForm(), bc: null, quote: null, err: '', edit: null, letter: null });

  function blankForm() {
    return { client_name: '', title: '', matter_type: 'litigation', jurisdiction: 'AU-NSW', law_firm: '', description: '', amount_at_stake: '', currency: 'AUD', outcome: '', urgency: 'normal',
      timekeepers: [{ name: '', initials: '', role: 'partner', agreed_rate: '' }], billing_increment_minutes: '6', estimate_total: '', estimate_revised: '', fixed_fee: '', start_date: '', end_date: '' };
  }
  const step = b => !(b.ack.client && b.ack.privilege) && !b.bc ? 'start' : !b.bc ? 'matter' : !b.bc.reports.length ? 'bills' : 'report';
  const STEPS = [['start', 'Before you start'], ['matter', 'The matter and what you agreed'], ['bills', 'Upload the bills'], ['report', 'Your report']];

  function render() {
    const b = B(), s = step(b), i = STEPS.findIndex(x => x[0] === s);
    root.innerHTML = `<div class="band case-head"><div class="wrap">
        <h1>Check a lawyer's bill</h1>
        <p class="lede" style="color:#dcefef">Find possible discrepancies such as double billing, padded hours, rates above what you agreed and work that wasn't needed, and get a letter to send the firm.</p>
      </div></div>
      <div class="band"><div class="wrap ws">
        <aside><ol class="track">${STEPS.map(([, l], k) => `<li class="${k < i ? 'done' : k === i ? 'now' : ''}">${esc(l)}</li>`).join('')}</ol>
          ${b.bc || b.ack.client ? '<button class="btn ghost small" data-bact="reset" style="margin-top:20px">Start a new check</button>' : ''}</aside>
        <div>${({ start, matter, bills, report })[s](b)}</div>
      </div></div>`;
  }

  const err = b => `<p class="err" role="alert">${esc(b.err)}</p>`;

  function start(b) {
    return `<section class="panel act"><h2>Before you upload anything</h2>
      <p><b>Your bills may be privileged.</b> Lawyers' invoices often describe advice and strategy. Sharing them can, in some places, risk losing legal professional privilege over that information. You can redact any description before the review runs, and your report stays private to you.</p>
      <p><b>Only the client may upload.</b> Upload a bill only if you are the client who received it, or someone the client has authorised in writing to act for them.</p>
      <label class="check"><input type="checkbox" id="b-client"${b.ack.client ? ' checked' : ''}> I am the client, or I am authorised in writing by the client to share these bills.</label>
      <label class="check"><input type="checkbox" id="b-priv"${b.ack.privilege ? ' checked' : ''}> I understand the privilege risk and that I can redact descriptions before the review.</label>
      <p class="muted" style="font-size:14px">This is a review of possible discrepancies, not legal advice and not a costs assessment. Every finding is a question for the firm, and many have innocent explanations.</p>
      ${err(b)}<div class="row"><button class="btn seal" data-bact="ack">Continue</button><button class="btn ghost" data-bact="ack-sample">Continue with a sample bill</button></div></section>`;
  }

  function matter(b) {
    const f = b.form, inp = (k, label, extra = '') => `<label>${label}<input id="bf-${k}" data-f="${k}" value="${esc(f[k])}" ${extra}></label>`;
    return `<section class="panel act"><h2>The matter and what you agreed</h2>
      <form id="bill-form" novalidate>
      <fieldset><legend>The matter</legend>
        ${inp('client_name', 'Your name', 'autocomplete="name"')}
        ${inp('title', 'What the lawyer was hired for', 'placeholder="Recovering unpaid invoices"')}
        <div class="grid2">
          <label>Type of matter<select id="bf-matter_type" data-f="matter_type">${opts(MATTER_TYPES, f.matter_type)}</select></label>
          <label>Where<select id="bf-jurisdiction" data-f="jurisdiction">${opts(JURISDICTIONS, f.jurisdiction)}</select></label>
          ${inp('law_firm', 'Law firm')}
          <label>How urgent was it<select id="bf-urgency" data-f="urgency">${opts([['normal', 'Normal'], ['urgent', 'Urgent'], ['very_urgent', 'Very urgent']], f.urgency)}</select></label>
          ${inp('amount_at_stake', 'Amount at stake', 'inputmode="decimal"')}
          ${inp('currency', 'Currency')}
        </div>
        <label>What happened<textarea id="bf-description" data-f="description" rows="4" placeholder="What the firm was engaged to do and how far the matter got">${esc(f.description)}</textarea></label>
        ${inp('outcome', 'Outcome so far', 'placeholder="Settled, still running, lost..."')}
      </fieldset>
      <fieldset><legend>What you agreed with the firm</legend>
        ${f.timekeepers.map((t, i) => `<div class="resp">
          <label>Name<input id="bt-name-${i}" data-t="${i}" data-k="name" value="${esc(t.name)}"></label>
          <label>Role<select id="bt-role-${i}" data-t="${i}" data-k="role">${opts(ROLES, t.role)}</select></label>
          <label>Agreed hourly rate<input id="bt-rate-${i}" data-t="${i}" data-k="agreed_rate" inputmode="decimal" value="${esc(t.agreed_rate)}"></label>
          ${f.timekeepers.length > 1 ? `<button type="button" class="btn ghost small" data-bact="tk-rm" data-i="${i}" style="margin-bottom:14px">Remove</button>` : '<span></span>'}
        </div>`).join('')}
        <button type="button" class="btn ghost small" data-bact="tk-add">Add a lawyer or staff member</button>
        <div class="grid2" style="margin-top:16px">
          ${inp('billing_increment_minutes', 'Billing unit in minutes', 'inputmode="numeric"')}
          ${inp('estimate_total', 'Estimate the firm gave', 'inputmode="decimal"')}
          ${inp('estimate_revised', 'Latest revised estimate', 'inputmode="decimal"')}
          ${inp('fixed_fee', 'Fixed fee, if any', 'inputmode="decimal"')}
          ${inp('start_date', 'Work started', 'type="date"')}
          ${inp('end_date', 'Work ended', 'type="date"')}
        </div>
      </fieldset></form>
      ${err(b)}<div class="row"><button class="btn seal" data-bact="create">Save and continue</button><button class="btn ghost" data-bact="sample">Fill with the sample matter</button></div></section>`;
  }

  function bills(b) {
    const bc = b.bc, E = bc.invoices.flatMap(i => i.entries), cur = bc.matter.currency;
    return `<section class="panel act"><h2>Upload the bills</h2>
      <p>Upload each invoice as a CSV export. The live service also reads LEDES files, text and PDF bills.</p>
      <div class="drop"><b>Choose a bill</b><input type="file" id="b-file" accept=".csv,.txt,.pdf,.ledes" aria-label="Choose a bill to upload"></div>
      ${bc.sample && !E.length ? '<button class="btn ghost small" data-bact="sample-bill">Load the sample bill</button>' : ''}
      ${err(b)}</section>
      ${E.length ? `<section class="panel"><h2>Check the entries</h2>
        <p>Redact any description that contains legal advice or strategy. Fix any line that was read wrongly. Redacted lines are still checked for arithmetic, rates and duplicates.</p>
        <div class="scroll"><table class="stack entries"><thead><tr><th>Entry</th><th>Date</th><th>Who</th><th>Description</th><th>Hours</th><th>Amount</th><th></th></tr></thead><tbody>
        ${E.map(e => `<tr id="row-${esc(e.id)}"><td>${esc(e.id)}</td><td>${esc(e.date || '')}</td><td>${esc(e.timekeeper)}</td>
          <td>${b.edit === e.id ? `<input id="b-edit" value="${esc(e.description)}" aria-label="Description"><button class="btn small" data-bact="edit-save" data-id="${esc(e.id)}">Save</button>` : e.redacted ? '<i class="muted">Redacted</i>' : esc(e.description)}</td>
          <td>${e.hours ?? ''}</td><td>${esc(amt(e.amount, cur))}</td>
          <td><div class="row"><button class="btn ghost small" data-bact="redact" data-id="${esc(e.id)}">${e.redacted ? 'Unredact' : 'Redact'}</button>${e.redacted || b.edit === e.id ? '' : `<button class="btn ghost small" data-bact="edit" data-id="${esc(e.id)}">Fix</button>`}</div></td></tr>`).join('')}
        </tbody></table></div>
        <p>${E.length} entries, ${esc(amt(E.reduce((s, e) => s + (e.amount || 0), 0), cur))} billed.</p>
      </section>
      <section class="panel act"><h2>Choose a review</h2>
        <div class="vs">
          <div class="vs-col"><h3>Quick check</h3><p class="big" style="font-size:32px">Free</p><p>Runs rules on every line: arithmetic, agreed rates, double billing, vague descriptions, overhead, billing units, long days and the estimate.</p><button class="btn" data-bact="quick">Run the quick check</button></div>
          <div class="vs-col"><h3>Full review</h3><p class="big" style="font-size:32px">${b.quote ? esc(amt(b.quote.fee_usd, 'USD')) : '…'}</p><p>Also assesses how complex the matter was, the reasonable hours for each task, and whether the right person did the work.</p><button class="btn seal" data-bact="full">Pay and run the full review</button></div>
        </div>${err(b)}</section>` : ''}`;
  }

  function report(b) {
    const bc = b.bc, r = bc.reports[bc.reports.length - 1], cur = r.currency;
    if (r.status !== 'released') return `<section class="panel act"><h2>A costs lawyer is checking your report</h2>
      <p>Every report is checked by a costs lawyer before you see it. You will be told as soon as it is ready.</p>
      ${r.demo ? `<div class="box" style="white-space:normal"><b>Prototype only: costs lawyer's view.</b> In the live service the reviewer releases reports from an internal tool.
        <label>Reviewer name<input id="b-reviewer" placeholder="Costs lawyer"></label>
        <label>Note to the client (optional)<textarea id="b-note" rows="2"></textarea></label>
        <button class="btn" data-bact="release">Release the report</button></div>` : '<button class="btn" data-bact="refresh">Check again</button>'}${err(b)}</section>`;
    const E = bc.invoices.flatMap(i => i.entries);
    const sev = [['high', 'Most likely charged in error'], ['medium', 'Questions for the firm'], ['low', 'Worth noting'], ['info', 'For information']];
    const fig = (l, v, s) => `<div><div class="muted">${l}</div><div class="big" style="font-size:clamp(24px,3vw,34px)${s ? ';color:var(--seal-ink)' : ''}">${esc(v)}</div></div>`;
    const c = r.complexity, rem = r.remedy;
    return `<section class="panel act"><h2>Your report</h2>
      ${r.demo ? '<p><span class="tag stub">Preview: quick-check rules run in your browser</span></p>' : ''}
      <p class="summary" style="font-size:18px;border-left:4px solid var(--teal);padding-left:14px">${esc(r.headline)}</p>
      <div class="figs">${fig('Billed', amt(r.billed_total, cur))}${fig('Likely overcharge', amt(r.likely_overcharge, cur), 1)}${fig('Firm should explain', amt(r.queried, cur))}${fig('Fair total, likely between', `${amt(r.fair_range_low, cur)} and ${amt(r.fair_range_high, cur)}`)}</div>
      ${r.reviewer_note ? `<p><b>Note from the costs lawyer:</b> ${esc(r.reviewer_note)}</p>` : ''}
      <div class="row"><button class="btn seal" data-bact="letter">Get a letter to send the firm</button></div>
      ${b.letter ? `<div class="box" id="b-letter">${esc(b.letter)}</div><button class="btn ghost small" data-bact="copy-letter">Copy the letter</button>` : ''}
    </section>
    ${c ? `<section class="panel"><h2>How complex the matter was: ${esc(c.level)} of 5, ${esc(c.label)}</h2>
      <ul>${(c.reasons || []).map(x => `<li>${esc(x)}</li>`).join('')}</ul>
      <p>Reasonable time for the whole matter: ${esc(c.total_reasonable_hours_low)} to ${esc(c.total_reasonable_hours_high)} hours. ${esc(c.expected_staffing || '')}</p>
      ${(c.factors || []).length ? `<h3>Fair-fee factors</h3><ul class="list">${c.factors.map(f => `<li><span><b>${esc(f.factor)}</b><br><span class="muted">${esc(f.assessment)}</span></span><span class="tag ${f.supports_fee === 'against' ? 'stub' : f.supports_fee === 'supports' ? 'ok' : ''}">${esc({ supports: 'Supports the fee', neutral: 'Neutral', against: 'Against the fee' }[f.supports_fee] || f.supports_fee)}</span></li>`).join('')}</ul>` : ''}
    </section>` : ''}
    <section class="panel"><h2>Possible discrepancies</h2>
      ${sev.map(([k, l]) => { const fs = r.findings.filter(f => f.severity === k); return fs.length ? `<h3>${l}</h3>${fs.map(f => `<details><summary>${esc(f.title)} <span class="muted">· ${esc(CATEGORY_LABEL[f.category] || f.category)}</span></summary>
        <p>${esc(f.explanation)}</p>
        ${f.likely_overcharge ? `<p>Likely overcharge: <b>${esc(amt(f.likely_overcharge, cur))}</b></p>` : ''}${f.queried ? `<p>Firm should explain: <b>${esc(amt(f.queried, cur))}</b></p>` : ''}
        <p class="muted">${esc(f.basis)}</p>
        ${f.entry_ids.length ? `<ul class="list">${f.entry_ids.map(id => { const e = E.find(x => x.id === id); return e ? `<li><span><b>${esc(e.id)}</b> ${esc(e.date || '')} · ${esc(e.timekeeper)} · ${e.redacted ? '<i>Redacted</i>' : esc(e.description)}</span><span>${esc(amt(e.amount, cur))}</span></li>` : ''; }).join('')}</ul>` : ''}
      </details>`).join('')}` : ''; }).join('')}
    </section>
    ${rem ? `<section class="panel"><h2>How to challenge the bill</h2>
      <p><b>${esc(rem.regime)}</b>${rem.fairness_test ? `. ${esc(rem.fairness_test)}` : ''}</p>
      <h3>Steps</h3><ol>${rem.steps.map(x => `<li>${esc(x)}</li>`).join('')}</ol>
      <h3>Deadlines</h3><ul>${rem.deadlines.map(x => `<li><b>${esc(x)}</b></li>`).join('')}</ul>
      ${rem.sources.length ? `<h3>Sources</h3><ul>${rem.sources.map(u => /^https:\/\//.test(u) ? `<li><a href="${esc(u)}" target="_blank" rel="noopener">${esc(u)}</a></li>` : '').join('')}</ul>` : ''}
      <p class="muted">${esc(rem.verify_note)}</p></section>` : ''}
    <section class="panel"><h2>Limitations</h2><ul>${r.limitations.map(x => `<li>${esc(x)}</li>`).join('')}</ul></section>`;
  }

  /* ---------- events ---------- */
  root.addEventListener('input', e => {
    const b = B(), t = e.target;
    if (t.dataset.f) b.form[t.dataset.f] = t.value;
    else if (t.dataset.t) b.form.timekeepers[+t.dataset.t][t.dataset.k] = t.value;
    else if (t.id === 'b-client') b.ack.client = t.checked;
    else if (t.id === 'b-priv') b.ack.privilege = t.checked;
    save();
  });
  root.addEventListener('change', async e => {
    if (e.target.id !== 'b-file') return;
    const b = B(), f = e.target.files[0]; if (!f) return;
    try {
      const text = /\.pdf$/i.test(f.name) ? null : await f.text();
      if (/\.csv$/i.test(f.name)) await api.addInvoice(b.bc, { csv: text, number: f.name });
      else if (/\.ledes$/i.test(f.name) || /^LEDES/.test(text || '')) await api.addInvoice(b.bc, { ledes: text, number: f.name });
      else await api.addInvoice(b.bc, { text, number: f.name });
      b.err = ''; await requote(b);
    } catch (x) { b.err = x.message; }
    save(); render();
  });
  async function requote(b) { try { b.quote = await api.estimate(b.bc); } catch { b.quote = null; } }
  const n = v => (v === '' || v == null ? null : Number(v));

  const acts = {
    ack: b => { if (!b.ack.client || !b.ack.privilege) throw new Error('Tick both boxes to continue.'); },
    'ack-sample': b => { b.ack = { client: true, privilege: true }; b.form = toForm(SAMPLE); b.sampleForm = true; },
    sample: b => { b.form = toForm(SAMPLE); b.sampleForm = true; },
    'tk-add': b => b.form.timekeepers.push({ name: '', initials: '', role: 'associate', agreed_rate: '' }),
    'tk-rm': (b, el) => b.form.timekeepers.splice(+el.dataset.i, 1),
    create: async b => {
      const f = b.form;
      if (!f.client_name.trim() || !f.title.trim()) throw new Error('Add your name and what the lawyer was hired for.');
      const tks = f.timekeepers.filter(t => t.name.trim()).map(t => ({ name: t.name.trim(), initials: t.name.trim().split(/\s+/).map(w => w[0]).join('').toUpperCase(), role: t.role, agreed_rate: n(t.agreed_rate) }));
      b.bc = await api.create({
        client_name: f.client_name.trim(),
        matter: { title: f.title.trim(), description: f.description.trim(), matter_type: f.matter_type, jurisdiction: f.jurisdiction, law_firm: f.law_firm.trim() || null, amount_at_stake: n(f.amount_at_stake), currency: (f.currency || 'AUD').trim().toUpperCase(), outcome: f.outcome.trim() || null, urgency: f.urgency },
        engagement: { timekeepers: tks, billing_increment_minutes: n(f.billing_increment_minutes) || 6, estimate_total: n(f.estimate_total), estimate_revised: n(f.estimate_revised), fixed_fee: n(f.fixed_fee), start_date: f.start_date || null, end_date: f.end_date || null },
      });
      b.bc.sample = !!b.sampleForm;
    },
    'sample-bill': async b => { await api.addInvoice(b.bc, { csv: SAMPLE_CSV, number: 'Sample invoice' }); await requote(b); },
    redact: async (b, el) => { const e = b.bc.invoices.flatMap(i => i.entries).find(x => x.id === el.dataset.id); await api.patchEntry(b.bc, e.id, { redacted: !e.redacted }); },
    edit: (b, el) => { b.edit = el.dataset.id; },
    'edit-save': async (b, el) => { await api.patchEntry(b.bc, el.dataset.id, { description: $('b-edit').value }); b.edit = null; },
    quick: async b => { await api.review(b.bc, 'rules'); },
    full: async b => { await api.review(b.bc, 'ai'); },
    release: async b => { await api.release(b.bc, $('b-reviewer').value.trim() || 'Costs lawyer', $('b-note').value.trim()); },
    refresh: async b => { const r = await api.report(b.bc); b.bc.reports[b.bc.reports.length - 1] = r; },
    letter: async b => { b.letter = await api.letter(b.bc); },
    'copy-letter': async b => { await navigator.clipboard.writeText(b.letter); },
    reset: () => { store.bill = null; },
  };
  const toForm = s => ({ ...blankForm(), client_name: s.client_name, ...Object.fromEntries(Object.entries(s.matter).map(([k, v]) => [k, v ?? ''])),
    timekeepers: s.engagement.timekeepers.map(t => ({ ...t, agreed_rate: String(t.agreed_rate ?? '') })),
    ...Object.fromEntries(Object.entries(s.engagement).filter(([k]) => k !== 'timekeepers').map(([k, v]) => [k, v == null ? '' : String(v)])) });

  root.addEventListener('click', async e => {
    const el = e.target.closest('[data-bact]'); if (!el) return;
    const b = B();
    try { await acts[el.dataset.bact](b, el); if (store.bill) store.bill.err = ''; }
    catch (x) { b.err = x.message || 'That did not work. Try again.'; }
    save(); render();
    if (['create', 'ack', 'ack-sample', 'quick', 'release', 'reset'].includes(el.dataset.bact)) window.scrollTo(0, 0);
  });

  return { render };
}
