// Judgingly prototype UI. All case logic lives in workflow.js; this file
// renders it and turns clicks into workflow actions.
import { CONFIG } from './config.js';
import { quote, money, estimatePages } from './fees.js';
import * as svc from './services.js';
import * as W from './workflow.js';
import { mountBills } from './billcheck-ui.js';

{
const KEY = 'judgingly.v1';
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const when = iso => new Date(iso).toLocaleString('en-AU', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
const kb = b => b >= 1e6 ? (b / 1e6).toFixed(1) + ' MB' : Math.max(1, Math.round(b / 1e3)) + ' KB';

let S = { cases: [], current: null, actor: {}, draft: null };
let ui = { declineAsk: false, delAsk: false, err: '' };

const save = () => { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch {} };
const load = () => { try { return JSON.parse(localStorage.getItem(KEY)); } catch { return null; } };
const cur = () => S.cases.find(c => c.id === S.current);
const me = c => c.parties.find(p => p.id === S.actor[c.id]) || c.parties[0];
const catLabel = k => CONFIG.categories.find(([x, l]) => x === k || l === k)?.[1] || k;
const pname = (c, id) => c.parties.find(p => p.id === id)?.name || '';

/* ---------- routing ---------- */
const VIEWS = ['home', 'start', 'case', 'privacy', 'bills'];
let bills;
function route() {
  const v = VIEWS.includes(location.hash.slice(1)) ? location.hash.slice(1) : 'home';
  for (const s of document.querySelectorAll('[data-view]')) s.hidden = s.dataset.view !== v;
  if (v === 'case') renderCase();
  if (v === 'bills') bills.render();
  window.scrollTo(0, 0);
}
document.addEventListener('click', e => {
  const b = e.target.closest('[data-go]');
  if (!b) return;
  const go = () => $(b.dataset.go)?.scrollIntoView({ behavior: 'smooth' });
  if (location.hash && location.hash !== '#home') { location.hash = 'home'; setTimeout(go, 50); } else go();
});

/* ---------- home: fee calculator ---------- */
function calc() {
  const n = +$('c-docs').value, pg = +$('c-pages').value, pa = +$('c-parties').value;
  $('o-docs').value = n; $('o-pages').value = pg; $('o-parties').value = pa;
  const q = quote(Array.from({ length: n }, () => ({ pages: pg })), Array.from({ length: pa }, (_, i) => 'p' + i));
  $('c-share').textContent = `${money(q.shares.p1)} each`;
  $('c-detail').textContent = `${money(q.total)} in total: ${money(q.cost)} of compute for ${q.pages.toLocaleString()} pages, plus a ${money(q.margin)} margin, split ${pa} ways.`;
}
for (const id of ['c-docs', 'c-pages', 'c-parties']) $(id).addEventListener('input', calc);

/* ---------- privacy ---------- */
function renderPrivacy() {
  const p = svc.contracts.privacyPolicy();
  $('privacy-body').innerHTML = (p.stub ? '<p><span class="tag stub">Draft placeholder</span></p>' : '') +
    p.sections.map(s => `<h3>${esc(s.heading)}</h3><p>${esc(s.text)}</p>`).join('');
}

/* ---------- start form ---------- */
const F = ['s-title', 's-name', 's-email', 's-org', 's-ctitle', 's-cdate', 's-juris', 's-cat', 's-summary', 's-remedy', 's-amount', 's-privacy', 's-training'];
const val = el => el.type === 'checkbox' ? el.checked : el.value;
function draft() { return S.draft || (S.draft = { f: {}, resps: [{ name: '', email: '', org: '' }] }); }
function renderResps() {
  const d = draft();
  $('s-resps').innerHTML = d.resps.map((r, i) => `<div class="resp">
    <label>Name<input id="r-name-${i}" data-i="${i}" data-k="name" value="${esc(r.name)}"></label>
    <label>Email<input id="r-email-${i}" type="email" data-i="${i}" data-k="email" value="${esc(r.email)}"></label>
    <label>Organisation<input id="r-org-${i}" data-i="${i}" data-k="org" value="${esc(r.org)}"></label>
    ${d.resps.length > 1 ? `<button type="button" class="btn ghost small" data-rm="${i}" style="margin-bottom:14px">Remove</button>` : '<span></span>'}
  </div>`).join('');
}
function fillStart() {
  $('s-juris').innerHTML = CONFIG.jurisdictions.map(j => `<option>${esc(j)}</option>`).join('');
  $('s-cat').innerHTML = CONFIG.categories.map(([k, l]) => `<option value="${esc(k)}">${esc(l)}</option>`).join('');
  const d = draft();
  for (const id of F) if (id in d.f) { const el = $(id); el.type === 'checkbox' ? (el.checked = d.f[id]) : (el.value = d.f[id]); }
  renderResps();
}
$('start-form').addEventListener('input', e => {
  const d = draft(), t = e.target;
  if (t.dataset.k) d.resps[+t.dataset.i][t.dataset.k] = t.value;
  else if (F.includes(t.id)) d.f[t.id] = val(t);
  save();
});
$('start-form').addEventListener('change', e => { if (F.includes(e.target.id)) { draft().f[e.target.id] = val(e.target); save(); } });
$('s-add').addEventListener('click', () => { draft().resps.push({ name: '', email: '', org: '' }); renderResps(); save(); });
$('s-resps').addEventListener('click', e => {
  const b = e.target.closest('[data-rm]'); if (!b) return;
  draft().resps.splice(+b.dataset.rm, 1); renderResps(); save();
});
$('s-sample').addEventListener('click', () => {
  S.draft = { f: {
    's-name': 'Sam Okafor', 's-email': 'sam@riverbend.example', 's-org': 'Riverbend Joinery',
    's-title': 'Unpaid balance for kitchen joinery', 's-ctitle': 'Kitchen fit-out subcontract', 's-cdate': '2026-06-02', 's-juris': 'Australia', 's-cat': 'construction',
    's-summary': 'Riverbend built and installed joinery for 14 apartments under the subcontract. Harbour Fitouts has paid 60% and is withholding the final $18,400, saying the benches were installed late. The delay was caused by Harbour changing the benchtop material on 3 August, which the contract allows for with a time extension.',
    's-remedy': 'Payment of the outstanding balance', 's-amount': '18400', 's-privacy': false, 's-training': false,
  }, resps: [{ name: 'Jordan Lee', email: 'jordan@harbourfitouts.example', org: 'Harbour Fitouts' }] };
  fillStart(); save();
});
$('start-form').addEventListener('submit', e => {
  e.preventDefault();
  const d = draft(), f = id => $(id).value.trim();
  for (const r of d.resps) if (r.email && !/^\S+@\S+\.\S+$/.test(r.email)) return ($('s-err').textContent = `Check the email for ${r.name || 'the other party'}.`);
  if (f('s-email') && !/^\S+@\S+\.\S+$/.test(f('s-email'))) return ($('s-err').textContent = 'Check your email address.');
  try {
    const c = W.createCase({
      claimant: { name: f('s-name'), email: f('s-email'), org: f('s-org') },
      respondents: d.resps.filter(r => r.name || r.email),
      title: f('s-title'), contract: { title: f('s-ctitle'), date: f('s-cdate') },
      jurisdiction: f('s-juris'), category: f('s-cat'),
      claim: { summary: f('s-summary'), remedy: f('s-remedy'), amount: f('s-amount') },
      consent: { privacy: $('s-privacy').checked, training: $('s-training').checked, version: svc.contracts.privacyPolicy().version },
    }, svc);
    S.cases.push(c); S.current = c.id; S.actor[c.id] = c.parties[0].id; S.draft = null;
    $('s-err').textContent = ''; $('start-form').reset(); fillStart(); save();
    location.hash = 'case';
  } catch (err) { $('s-err').textContent = err.message; }
});

/* ---------- case workspace ---------- */
function renderCase() {
  const root = $('case-root'), c = cur();
  if (!c) {
    root.innerHTML = `<div class="band empty"><div class="wrap narrow">
      <h1>No case open</h1><p class="sub" style="margin-inline:auto">Register a dispute to start one, or open a sample case to walk through every step, switching between the parties as you go.</p>
      <div class="row" style="justify-content:center"><a class="btn seal" href="#start">Register a dispute</a><button class="btn ghost" data-act="sample">Open a sample case</button></div>
      ${S.cases.length ? switcher() : ''}</div></div>`;
    return;
  }
  const m = me(c);
  root.innerHTML = head(c, m) + `<div class="band"><div class="wrap ws">
    <aside>${track(c)}${switcher(c)}</aside>
    <div>${action(c, m)}${decisions(c)}${assessment(c, m)}${docs(c, m)}${fees(c)}${outbox(c, m)}${logs(c)}</div>
  </div></div>`;
  const h = $('ag-hash');
  if (h && c.agreement) svc.sha256(c.agreement.text).then(x => (h.textContent = x));
  const dz = $('drop');
  if (dz) {
    dz.addEventListener('dragover', e => { e.preventDefault(); dz.classList.add('over'); });
    dz.addEventListener('dragleave', () => dz.classList.remove('over'));
    dz.addEventListener('drop', e => { e.preventDefault(); dz.classList.remove('over'); upload([...e.dataTransfer.files]); });
    $('f-in').addEventListener('change', e => upload([...e.target.files]));
  }
}

function head(c, m) {
  const label = c.stage === 'fee' && W.openInvoice(c).next === 'deciding' ? 'Fee for further evidence' : W.STAGE_LABEL[c.stage];
  return `<div class="case-head band"><div class="wrap">
    <div class="meta"><span>Case ${esc(c.ref)}</span><span>${esc(c.jurisdiction)}</span><span>${esc(catLabel(c.category))}</span>${c.round ? `<span>Appeal ${c.round} of ${CONFIG.maxAppeals}</span>` : ''}</div>
    <h1>${esc(c.parties[0].name)} v ${esc(c.parties.slice(1).map(p => p.name).join(', '))}</h1>
    <div class="meta"><span>${esc(c.title || c.contract.title)}</span><span>Now: <b style="color:#fff">${esc(label)}</b></span></div>
    <div class="as" role="group" aria-label="View the case as"><span>Viewing as</span>
      ${c.parties.map(p => `<button data-act="actor" data-id="${esc(p.id)}" aria-pressed="${p.id === m.id}">${esc(p.name)} · ${p.role === 'claimant' ? 'registered it' : 'other party'}</button>`).join('')}
    </div>
    <p class="fine">Prototype: switch party to play each side. In the live service each party signs in and sees only their own view.</p>
  </div></div>`;
}

function track(c) {
  const list = c.round ? ['appeal', 'fee', 'evidence', 'deciding', 'decided'] : W.STAGES;
  let at = c.stage === 'fee' && W.openInvoice(c).next === 'deciding' ? 'evidence' : c.stage;
  const i = c.stage === 'final' ? list.length : c.stage === 'declined' ? 0 : list.indexOf(at);
  const label = s => s === 'decided' ? 'Decision issued' : s === 'fee' ? 'Assessment and fee' : s === 'appeal' ? 'Appeal grounds and new evidence' : W.STAGE_LABEL[s];
  return `<h3>${c.round ? `Appeal ${c.round}` : 'Progress'}</h3><ol class="track">${list.map((s, k) =>
    `<li class="${k < i ? 'done' : k === i ? 'now' : ''}">${esc(label(s))}</li>`).join('')}
    ${c.stage === 'declined' ? '<li class="now">Declined</li>' : ''}${c.stage === 'unsuitable' ? '<li class="now">Not suitable for arbitration</li>' : ''}${c.stage === 'final' ? '<li class="done">Final</li>' : ''}</ol>
    <p class="muted" style="font-size:14px">Waiting on: ${esc(W.waitingOn(c).map(p => p.name).join(', ') || 'no one')}</p>`;
}

function switcher(c) {
  const others = S.cases.filter(x => x !== c);
  return `<div style="margin-top:28px">
    ${others.length ? `<h3>Other cases</h3><ul class="list">${others.map(x => `<li><button class="link" data-act="open" data-id="${esc(x.id)}">${esc(x.ref)} · ${esc(x.parties[0].name)}</button></li>`).join('')}</ul>` : ''}
    <div class="row"><a class="btn ghost small" href="#start">New case</a><button class="btn ghost small" data-act="sample">Sample case</button>
    ${c ? `<button class="btn ghost small" data-act="${ui.delAsk ? 'del' : 'del-ask'}">${ui.delAsk ? 'Confirm: delete this case' : 'Delete case'}</button>` : ''}</div></div>`;
}

const err = () => `<p class="err" role="alert">${esc(ui.err)}</p>`;
const uploader = (hint) => `<div class="drop" id="drop"><b>Drop files here</b><div class="muted">${esc(hint)}</div><input type="file" id="f-in" multiple aria-label="Choose files to upload"></div>
  <details><summary>Or write a statement</summary>
    <label>Title<input id="st-title" placeholder="Witness statement of ..."></label>
    <label>Statement<textarea id="st-text" rows="5"></textarea></label>
    <button class="btn ghost small" data-act="statement">Add statement</button></details>`;

function action(c, m) {
  const P = (title, body) => `<section class="panel act"><h2>${title}</h2>${body}${err()}</section>`;
  const others = c.parties.filter(p => p.id !== m.id);
  switch (c.stage) {
    case 'invited':
      if (m.role === 'respondent' && m.joined === null) return P(`${esc(c.parties[0].name)} wants to resolve a dispute with you`, `
        <p>${esc(c.parties[0].name)} has registered a dispute about "${esc(c.title || c.contract.title)}" and invited you to settle it with Judgingly.</p>
        <div class="box">${esc(c.claim.summary)}</div>
        <ul><li>You pay only for the computing it takes to review the documents, split equally.</li>
        <li>You get a written decision with every reason set out.</li><li>Either side can appeal, up to ${CONFIG.maxAppeals} times.</li></ul>
        <p>If you decline, ${esc(c.parties[0].name)} may take this to court, which usually takes far longer and costs far more.</p>
        <label>Your side, in brief<textarea id="a-pos" rows="4" placeholder="What you say happened"></textarea></label>
        <label class="check"><input type="checkbox" id="a-priv"> I have read and accept the <a href="#privacy">privacy policy</a>.</label>
        <label class="check"><input type="checkbox" id="a-train"> I agree that material from this case may be used to train and improve Judgingly.</label>
        <div class="row"><button class="btn seal" data-act="join">Agree to resolve with Judgingly</button>
        ${ui.declineAsk ? '<button class="btn ghost" data-act="decline">Confirm: decline</button><button class="btn ghost" data-act="decline-cancel">Keep the invitation</button>' : '<button class="btn ghost" data-act="decline-ask">Decline</button>'}</div>`);
      return P('Waiting for the other parties to respond', `
        <ul class="list">${c.parties.slice(1).map(p => `<li><span>${esc(p.name)} <span class="muted">${esc(p.email)}</span></span>${p.joined ? '<span class="tag ok">Agreed</span>' : '<span class="tag">Invited</span>'}</li>`).join('')}</ul>
        <details><summary>The invitation they received</summary><div class="box">${esc(W.invitation(c, c.parties.find(p => p.joined === null) || c.parties[1]))}</div></details>`);
    case 'declined': {
      const d = c.parties.find(p => p.joined === false);
      return P(d.id === m.id ? 'You declined Judgingly' : `${esc(d.name)} declined`, m.role === 'claimant'
        ? '<p>The other party will not resolve this dispute with Judgingly. You may pursue it in another way, such as through a court or tribunal. Get legal advice about your options and any time limits.</p>'
        : `<p>${esc(c.parties[0].name)} has been told and may take the dispute to court.</p>`);
    }
    case 'signing': {
      const signed = c.agreement.signatures.find(s => s.partyId === m.id);
      return P('Sign the arbitration agreement', `
        ${c.agreement.stub ? '<p><span class="tag stub">Draft template, pending legal review</span></p>' : ''}
        <div class="box" tabindex="0" aria-label="Agreement text">${esc(c.agreement.text)}</div>
        <p class="muted" style="font-size:14px">Fingerprint (SHA-256): <code id="ag-hash">…</code></p>
        <ul class="list">${c.parties.map(p => { const s = c.agreement.signatures.find(x => x.partyId === p.id); return `<li><span>${esc(p.name)}</span>${s ? `<span class="tag ok">Signed ${esc(when(s.at))}</span>` : '<span class="tag">Not signed</span>'}</li>`; }).join('')}</ul>
        ${signed ? '<p>You have signed. Waiting for the others.</p>' : `
        <label>Type your full name to sign<input id="g-name" autocomplete="off" placeholder="${esc(m.name)}"></label>
        <label class="check"><input type="checkbox" id="g-agree"> I have read this agreement and agree to be bound by it.</label>
        <button class="btn seal" data-act="sign">Sign the agreement</button>`}`);
    }
    case 'documents':
      return P('Upload your documents', `
        <p>Add agreements, correspondence, invoices, photos and anything else you want considered. Everything you upload is shared with the other parties.</p>
        ${m.docsDone ? '' : uploader('PDF, Word, images or text. The fee is based on how many pages there are.')}
        ${m.docsDone ? `<p>You've finished uploading. Waiting for ${esc(W.waitingOn(c).map(p => p.name).join(', '))}.</p>`
          : `<button class="btn seal" data-act="docs-done">I've finished uploading</button>`}`);
    case 'fee': {
      const inv = W.openInvoice(c), paid = inv.paid[m.id];
      return P(inv.next === 'deciding' ? 'Fee for the further evidence' : 'Your share of the fee', `
        ${inv.next === 'evidence' ? '<p>The preliminary assessment is ready below. Once every party has paid, there is a last call for any further evidence.</p>' : '<p>New material was added in the last call for evidence, so its review is quoted separately.</p>'}
        ${invoice(c, inv)}
        <p>Your share: <b>${esc(money(inv.shares[m.id]))}</b></p>
        ${paid ? `<p><span class="tag ok">Paid ${esc(when(paid))}</span> Waiting for ${esc(W.waitingOn(c).map(p => p.name).join(', '))}.</p>` : '<button class="btn seal" data-act="pay">Pay my share</button> <span class="muted" style="font-size:14px">Prototype: no payment is taken.</span>'}`);
    }
    case 'evidence':
      return P('Do you have any further documents or evidence?', `
        <p>This is the last chance to add material before the decision. Anything new is shared with the other parties and reopens this step so they can answer it.</p>
        ${m.evidenceDone ? `<p>You have confirmed you have nothing further. Waiting for ${esc(W.waitingOn(c).map(p => p.name).join(', '))}.</p>` : uploader('Further documents or evidence') + '<button class="btn seal" data-act="nothing">I have nothing further</button>'}`);
    case 'deciding':
      return P('The decision is being prepared', '<p>All material is in. The decision will appear here.</p>');
    case 'decided': {
      const left = W.appealsLeft(c);
      return P('The decision has been issued', `
        <p>Read the decision below. You can accept it, or appeal by giving your grounds and new documents or evidence. ${left} of ${CONFIG.maxAppeals} appeals remain.</p>
        ${m.accepted === c.round ? '<p><span class="tag ok">You accepted this decision</span></p>' : '<button class="btn" data-act="accept">Accept the decision</button>'}
        <details ${ui.err ? 'open' : ''}><summary>Appeal this decision</summary>
          <label>Grounds of appeal<textarea id="ap-grounds" rows="4" placeholder="Where the decision went wrong, and what new material shows it"></textarea></label>
          <button class="btn seal" data-act="appeal">Lodge appeal ${c.appeals.length + 1} of ${CONFIG.maxAppeals}</button></details>`);
    }
    case 'appeal': {
      const ap = W.currentAppeal(c);
      if (ap.partyId !== m.id) return P(`${esc(pname(c, ap.partyId))} has appealed`, `<div class="box">${esc(ap.grounds)}</div><p>Once they submit their new material and the fee is paid, you can answer with further evidence of your own.</p>`);
      const n = c.docs.filter(d => d.round === c.round && d.partyId === m.id).length;
      return P(`Add new material for appeal ${c.round}`, `<div class="box">${esc(ap.grounds)}</div>
        ${uploader('New documents or evidence for the appeal')}
        <button class="btn seal" data-act="submit-appeal" ${n ? '' : 'disabled'}>Submit appeal</button> <span class="muted" style="font-size:14px">${n ? `${n} new item${n > 1 ? 's' : ''} added` : 'Add at least one new item first'}</span>`);
    }
    case 'unsuitable':
      return P('This dispute cannot be decided by arbitration', `<div class="box">${esc(c.unsuitable.reason)}</div>
        ${c.unsuitable.forum ? `<p>Suggested forum: <b>${esc(c.unsuitable.forum)}</b></p>` : ''}<p>No fee has been charged for this stage.</p>`);
    case 'final':
      return P('This case is closed', `<p>${W.appealsLeft(c) ? 'All parties accepted the decision.' : `All ${CONFIG.maxAppeals} appeals have been used.`} The latest decision below is final.</p>`);
  }
  return '';
}

function invoice(c, inv) {
  return `<div class="inv">
    <span>${esc(inv.documents)} document${inv.documents === 1 ? "" : "s"}, about ${esc(inv.pages.toLocaleString())} pages</span><span>${esc(inv.tokens.toLocaleString())} tokens</span>
    <span>Estimated compute</span><span>${esc(money(inv.cost))}</span>
    <span>Margin (${inv.marginRate * 100}%)</span><span>${esc(money(inv.margin))}</span>
    <span class="tot">Total</span><span class="tot">${esc(money(inv.total))}</span>
    ${c.parties.map(p => `<span>${esc(p.name)}${inv.paid[p.id] ? ' · paid' : ''}</span><span>${esc(money(inv.shares[p.id]))}</span>`).join('')}
  </div>`;
}

function assessment(c, m) {
  const a = c.assessments[c.assessments.length - 1];
  if (!a) return '';
  const mine = a.infoRequests.filter(r => r.partyId === m.id);
  return `<section class="panel"><h2>Preliminary assessment${a.round ? ` · appeal ${a.round}` : ''}</h2>
    ${a.stub ? '<p><span class="tag stub">Placeholder from the stub engine</span></p>' : ''}
    <h3>Agreed</h3><ul>${a.agreed.map(x => `<li>${esc(x)}</li>`).join('')}</ul>
    <h3>Disputed</h3><ul>${a.disputed.map(x => `<li>${esc(x)}</li>`).join('')}</ul>
    <h3>Scope</h3><p>${esc(a.scope)}</p>
    ${a.infoRequests.length ? `<h3>Information requested</h3><ul>${a.infoRequests.map(r => `<li${mine.includes(r) ? ' style="font-weight:600"' : ''}>${esc(r.text)}</li>`).join('')}</ul>` : ''}
  </section>`;
}

function decisions(c) {
  if (!c.decisions.length) return '';
  return [...c.decisions].reverse().map((d, i) => `<section class="panel decision">
    <h2>${d.round ? `Decision on appeal ${d.round}` : 'Decision'}${i ? ' (superseded)' : ''}</h2>
    <p class="muted">${esc(when(d.at))}${d.stub ? ' · <span class="tag stub">Placeholder, no analysis performed</span>' : ''}</p>
    <h3>Summary</h3><p class="summary">${esc(d.summary)}</p>
    <h3>Decision</h3><p>${esc(d.decision)}</p>
    <h3>Reasons</h3>${d.reasons.map(r => `<details ${i ? '' : 'open'}><summary>${esc(r.heading)}</summary><p>${esc(r.text)}</p></details>`).join('')}
    ${d.authorities.length ? `<h3>Authorities</h3><ul>${d.authorities.map(a => `<li>${esc(a)}</li>`).join('')}</ul>` : ''}
  </section>`).join('');
}

function docs(c, m) {
  if (!c.docs.length) return '';
  const open = ['documents', 'evidence', 'appeal'].includes(c.stage);
  return `<section class="panel"><h2>Documents and evidence</h2><ul class="list">${c.docs.map(d => `<li>
    <span><b>${esc(d.name)}</b><br><span class="muted" style="font-size:14px">${esc(pname(c, d.partyId))} · ${d.round ? `appeal ${d.round}` : d.stage === 'evidence' ? 'further evidence' : 'first upload'} · about ${estimatePages(d)} page${estimatePages(d) > 1 ? 's' : ''}${d.size ? ` · ${kb(d.size)}` : ''}</span></span>
    ${open && d.partyId === m.id && !d.invoiced ? `<button class="btn ghost small" data-act="rm-doc" data-id="${esc(d.id)}">Remove</button>` : ''}
  </li>`).join('')}</ul><p class="muted" style="font-size:14px">Prototype: file names and sizes are kept, not the files themselves.</p></section>`;
}

function fees(c) {
  if (!c.invoices.length) return '';
  return `<section class="panel"><h2>Fees</h2><ul class="list">${c.invoices.map(i => `<li><span>${esc(i.label)}${i.round ? ` · appeal ${i.round}` : ''}</span>
    <span>${esc(money(i.total))} ${c.parties.every(p => i.paid[p.id]) ? '<span class="tag ok">Paid</span>' : '<span class="tag">Due</span>'}</span></li>`).join('')}</ul>
    <p class="muted" style="font-size:14px">Total so far ${esc(money(c.invoices.reduce((s, i) => s + i.total, 0)))}.</p></section>`;
}

function outbox(c, m) {
  const msgs = c.outbox.filter(x => x.partyId === m.id).reverse();
  if (!msgs.length) return '';
  return `<section class="panel"><h2>Notifications to ${esc(m.name)}</h2><p class="muted" style="font-size:14px">Prototype: these show what would be emailed. Nothing is sent.</p>
    ${msgs.map(x => `<details><summary>${esc(x.subject)} <span class="muted">· ${esc(when(x.at))}</span></summary><div class="box">${esc(x.body)}</div></details>`).join('')}</section>`;
}

function logs(c) {
  return `<section class="panel log"><h2>Activity</h2><ul class="list">${[...c.log].reverse().map(l => `<li><span><time>${esc(when(l.at))}</time>${esc(l.text)}</span></li>`).join('')}</ul></section>`;
}

/* ---------- uploads ---------- */
async function readDoc(f) {
  const d = { name: f.name, size: f.size, type: f.type };
  try {
    if ((f.type.startsWith('text/') || /\.(txt|md|csv|eml)$/i.test(f.name)) && f.size < 2e5) d.text = await f.text();
    else if ((f.type === 'application/pdf' || /\.pdf$/i.test(f.name)) && f.size < 2e7) {
      const s = new TextDecoder('latin1').decode(await f.arrayBuffer());
      const n = (s.match(/\/Type\s*\/Page(?![s\w])/g) || []).length;
      if (n) d.pages = n;
    }
  } catch {}
  return d;
}
async function upload(files) {
  const c = cur(); if (!c || !files.length) return;
  try { for (const f of files) W.addDocument(c, me(c).id, await readDoc(f)); ui.err = ''; }
  catch (e) { ui.err = e.message; }
  save(); renderCase();
}

/* ---------- actions ---------- */
async function sample() {
  const c = W.createCase({
    claimant: { name: 'Sam Okafor', email: 'sam@riverbend.example', org: 'Riverbend Joinery' },
    respondents: [{ name: 'Jordan Lee', email: 'jordan@harbourfitouts.example', org: 'Harbour Fitouts' }],
    title: 'Unpaid balance for kitchen joinery', contract: { title: 'Kitchen fit-out subcontract', date: '2026-06-02' }, jurisdiction: 'Australia', category: 'construction',
    claim: { summary: 'Riverbend built and installed joinery for 14 apartments. Harbour Fitouts has paid 60% and is withholding the final $18,400, saying the benches were installed late. Riverbend says the delay came from Harbour changing the benchtop material on 3 August.', remedy: 'Payment of the outstanding balance', amount: '18400' },
    consent: { privacy: true, training: true },
  }, svc);
  const [a, b] = c.parties;
  W.respond(c, b.id, { accept: true, consent: { privacy: true, training: true }, position: 'Installation finished five weeks after the agreed date. The material change added at most one week, and the contract allows liquidated damages of $500 a day.' }, svc);
  const h = await svc.sha256(c.agreement.text);
  for (const p of c.parties) W.sign(c, p.id, { typedName: p.name, agreed: true, hash: h }, svc);
  W.addDocument(c, a.id, { name: 'Subcontract - signed.pdf', size: 1.2e6, type: 'application/pdf', pages: 22 });
  W.addDocument(c, a.id, { name: 'Variation email 3 Aug.eml', size: 9e3, type: 'message/rfc822', pages: 2 });
  W.addDocument(c, a.id, { name: 'Progress claims and payments.xlsx', size: 4.8e4, pages: 3 });
  W.addDocument(c, b.id, { name: 'Site diary June-September.pdf', size: 3.4e6, type: 'application/pdf', pages: 41 });
  c.sample = true;
  S.cases.push(c); S.current = c.id; S.actor[c.id] = b.id;
  await W.markDocsDone(c, a.id, svc);
}

const actions = {
  sample, open: el => { S.current = el.dataset.id; },
  actor: el => { S.actor[cur().id] = el.dataset.id; },
  'del-ask': () => { ui.delAsk = true; },
  del: () => { S.cases = S.cases.filter(c => c !== cur()); S.current = S.cases[S.cases.length - 1]?.id || null; },
  'decline-ask': () => { ui.declineAsk = true; }, 'decline-cancel': () => {},
  decline: c => W.respond(c, me(c).id, { accept: false }, svc),
  join: c => W.respond(c, me(c).id, { accept: true, position: $('a-pos').value, consent: { privacy: $('a-priv').checked, training: $('a-train').checked, version: svc.contracts.privacyPolicy().version } }, svc),
  sign: async c => W.sign(c, me(c).id, { typedName: $('g-name').value, agreed: $('g-agree').checked, hash: await svc.sha256(c.agreement.text) }, svc),
  statement: c => {
    const t = $('st-text').value.trim(); if (!t) throw new Error('Write the statement first');
    W.addDocument(c, me(c).id, { name: $('st-title').value.trim() || 'Written statement', text: t, type: 'text/plain', size: t.length });
  },
  'rm-doc': (c, el) => W.removeDocument(c, me(c).id, el.dataset.id),
  'docs-done': c => W.markDocsDone(c, me(c).id, svc),
  pay: c => W.pay(c, me(c).id, svc),
  nothing: c => W.confirmNothingFurther(c, me(c).id, svc),
  accept: c => W.acceptOutcome(c, me(c).id),
  appeal: c => W.startAppeal(c, me(c).id, { grounds: $('ap-grounds').value }, svc),
  'submit-appeal': c => W.submitAppeal(c, me(c).id, svc),
};
const UI_ONLY = ['sample', 'open', 'actor', 'del-ask', 'del'];
$('case-root').addEventListener('click', async e => {
  const el = e.target.closest('[data-act]'); if (!el) return;
  const a = el.dataset.act, c = cur();
  const keepAsk = a === 'decline-ask', keepDel = a === 'del-ask';
  try {
    UI_ONLY.includes(a) ? await actions[a](el) : await actions[a](c, el);
    ui.err = '';
  } catch (x) { ui.err = x.message; }
  if (!keepAsk) ui.declineAsk = false;
  if (!keepDel) ui.delAsk = false;
  save(); renderCase();
  if (['actor', 'open', 'sample', 'del'].includes(a)) window.scrollTo(0, 0);
});

/* ---------- boot ---------- */
function start(data) {
  const d = data && Array.isArray(data.cases) ? data : load();
  if (d && Array.isArray(d.cases)) S = { cases: d.cases, current: d.current, actor: d.actor || {}, draft: d.draft || null, bill: d.bill || null };
  bills = mountBills(S, save);
  window.claude?.hot?.snapshot?.(() => S);
  calc(); renderPrivacy(); fillStart(); route();
  addEventListener('hashchange', route);
}
const hot = window.claude?.hot;
hot?.ready ? hot.ready(start) : start(hot?.data ?? null);
}
