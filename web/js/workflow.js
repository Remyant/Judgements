// The dispute workflow as a state machine. No UI code here, so it runs in
// the browser and in Node tests. Every action checks the stage, changes the
// case and writes the activity log.
//
// Stages, in order:
//   invited    other parties are asked to join (claimant has registered)
//   declined   a party declined; the claimant may go to court
//   signing    everyone joined; all must e-sign the arbitration agreement
//   documents  both sides upload documents, then mark themselves done
//   fee        assessment is ready; each party pays its share of the fee
//   evidence   last call for further documents or evidence
//   deciding   the engine is producing the reasoned outcome
//   decided    outcome issued; any party may appeal (up to the limit)
//   appeal     appellant gives grounds and new material, then submits
//   final      no appeals left, or all parties accept the outcome
import { CONFIG } from './config.js';
import { quote } from './fees.js';

export const STAGES = ['invited', 'signing', 'documents', 'fee', 'evidence', 'deciding', 'decided'];
export const STAGE_LABEL = {
  invited: 'Other parties invited', declined: 'Declined', signing: 'Sign the agreement',
  documents: 'Upload documents', fee: 'Assessment and fee', evidence: 'Further evidence',
  deciding: 'Decision being prepared', unsuitable: 'Not suitable for arbitration', decided: 'Decision issued', appeal: 'Appeal lodged', final: 'Final',
};

const now = () => new Date().toISOString();
const uid = p => p + Math.random().toString(36).slice(2, 9);
const fail = m => { throw new Error(m); };

function log(c, text, partyId = null) { c.log.push({ at: now(), text, partyId }); }
function party(c, id) { return c.parties.find(p => p.id === id) || fail('Unknown party'); }
function expect(c, ...stages) { if (!stages.includes(c.stage)) fail(`Not allowed at stage "${c.stage}"`); }
function notifyAll(c, svc, subject, body, except) {
  for (const p of c.parties) if (p.id !== except) c.outbox.push(svc.notifier.send(c, p, subject, body(p)));
}

export function createCase(input, svc) {
  const need = ['name', 'email'];
  for (const k of need) if (!input.claimant?.[k]) fail(`Claimant ${k} is required`);
  if (!input.respondents?.length) fail('At least one other party is required');
  for (const r of input.respondents) if (!r.name || !r.email) fail('Each other party needs a name and email');
  if (!input.claim?.summary) fail('Describe the dispute');
  if (!input.consent?.privacy || !input.consent?.training) fail('The privacy policy and training use must be accepted');

  const at = now();
  const c = {
    id: uid('c_'), ref: 'JG-' + Math.floor(100000 + Math.random() * 900000), createdAt: at,
    jurisdiction: input.jurisdiction || CONFIG.jurisdictions[0], category: input.category || 'Other',
    title: (input.title || '').trim() || input.category || 'Dispute',
    contract: { title: input.contract?.title || '', date: input.contract?.date || '' },
    claim: { summary: input.claim.summary, remedy: input.claim.remedy || '', amount: input.claim.amount || '', currency: input.claim.currency || CONFIG.currency },
    parties: [
      { id: uid('p_'), role: 'claimant', ...pick(input.claimant), joined: true, consent: { privacy: at, training: at, version: input.consent.version || 'draft-0' } },
      ...input.respondents.map(r => ({ id: uid('p_'), role: 'respondent', ...pick(r), joined: null, consent: null })),
    ],
    stage: 'invited', round: 0, agreement: null, docs: [], invoices: [], assessments: [], decisions: [], appeals: [],
    outbox: [], log: [],
  };
  log(c, `${c.parties[0].name} registered the dispute.`, c.parties[0].id);
  for (const p of c.parties.slice(1)) {
    c.outbox.push(svc.notifier.send(c, p, `${c.parties[0].name} has registered a dispute with you on Judgingly`, invitation(c, p)));
    log(c, `Invitation sent to ${p.name}.`);
  }
  return c;
}

const pick = p => ({ name: p.name.trim(), email: p.email.trim(), org: (p.org || '').trim() });

export function invitation(c, p) {
  return `Hello ${p.name},

${c.parties[0].name} has registered a dispute with you on Judgingly (case ${c.ref}).

Their summary: ${c.claim.summary}

You are invited to resolve it with Judgingly instead of in court. The fee is based only on the computing needed to review the documents, and it is split equally between the parties. Every decision comes with detailed written reasons, and either side can appeal up to ${CONFIG.maxAppeals} times.

If you decline, ${c.parties[0].name} may take the dispute to court, which usually takes far longer and costs far more.

Open your case to join or decline.`;
}

// A respondent joins (with consent and their side of the story) or declines.
export function respond(c, partyId, { accept, consent, position }, svc) {
  expect(c, 'invited');
  const p = party(c, partyId);
  if (p.role !== 'respondent') fail('Only invited parties respond');
  if (p.joined !== null) fail('Already responded');
  if (!accept) {
    p.joined = false; c.stage = 'declined';
    log(c, `${p.name} declined to resolve the dispute with Judgingly.`, p.id);
    notifyAll(c, svc, `${p.name} declined Judgingly for case ${c.ref}`, () => `${p.name} declined to resolve the dispute through Judgingly. You may pursue other options, such as court.`, p.id);
    return c;
  }
  if (!consent?.privacy || !consent?.training) fail('The privacy policy and training use must be accepted');
  const at = now();
  p.joined = true; p.consent = { privacy: at, training: at, version: consent.version || 'draft-0' }; p.position = (position || '').trim();
  log(c, `${p.name} agreed to resolve the dispute with Judgingly.`, p.id);
  if (c.parties.every(q => q.joined)) {
    const a = svc.contracts.arbitrationAgreement(c);
    c.agreement = { ...a, createdAt: at, hash: null, signatures: [] };
    c.stage = 'signing';
    log(c, 'All parties joined. The arbitration agreement is ready to sign.');
    notifyAll(c, svc, `Sign the arbitration agreement for case ${c.ref}`, () => 'All parties have agreed to use Judgingly. Please read and sign the arbitration agreement.');
  }
  return c;
}

// hash must be the SHA-256 of agreement.text, computed by the caller.
export function sign(c, partyId, { typedName, agreed, hash }, svc) {
  expect(c, 'signing');
  const p = party(c, partyId);
  if (c.agreement.signatures.some(s => s.partyId === p.id)) fail('Already signed');
  if (!agreed) fail('Tick the box to agree to be bound');
  if (norm(typedName) !== norm(p.name)) fail(`Type your full name exactly as "${p.name}"`);
  if (c.agreement.hash && hash !== c.agreement.hash) fail('The agreement changed since others signed');
  c.agreement.hash = hash;
  c.agreement.signatures.push({ partyId: p.id, typedName: typedName.trim(), at: now(), hash });
  log(c, `${p.name} signed the arbitration agreement.`, p.id);
  if (c.agreement.signatures.length === c.parties.length) {
    c.stage = 'documents';
    log(c, 'Agreement signed by all parties. Document upload is open.');
    notifyAll(c, svc, `Upload your documents for case ${c.ref}`, () => 'The agreement is signed by everyone. Upload the documents and evidence you want considered, then mark yourself as done.');
  }
  return c;
}
const norm = s => (s || '').trim().replace(/\s+/g, ' ').toLowerCase();

const OPEN_FOR_DOCS = ['documents', 'evidence', 'appeal'];
export function addDocument(c, partyId, doc) {
  expect(c, ...OPEN_FOR_DOCS);
  const p = party(c, partyId);
  const d = { id: uid('d_'), partyId: p.id, round: c.round, stage: c.stage, at: now(), invoiced: false,
    name: doc.name, size: doc.size || 0, type: doc.type || '', pages: doc.pages || null, text: doc.text ?? null, note: doc.note || '' };
  c.docs.push(d);
  log(c, `${p.name} uploaded "${d.name}".`, p.id);
  // New material reopens the round for everyone else so they can answer it.
  if (c.stage === 'evidence') for (const q of c.parties) q.evidenceDone = false;
  if (c.stage === 'documents') p.docsDone = false;
  return d;
}

export function removeDocument(c, partyId, docId) {
  expect(c, ...OPEN_FOR_DOCS);
  const d = c.docs.find(x => x.id === docId) || fail('Unknown document');
  if (d.partyId !== partyId) fail('You can only remove your own documents');
  if (d.invoiced) fail('This document is already part of a paid assessment');
  c.docs.splice(c.docs.indexOf(d), 1);
  log(c, `${party(c, partyId).name} removed "${d.name}".`, partyId);
}

export async function markDocsDone(c, partyId, svc) {
  expect(c, 'documents');
  const p = party(c, partyId);
  p.docsDone = true;
  log(c, `${p.name} has finished uploading.`, p.id);
  if (c.parties.every(q => q.docsDone)) await assessAndQuote(c, svc, 'evidence');
  return c;
}

async function assessAndQuote(c, svc, next) {
  const a = await svc.analysis.assess(c);
  c.assessments.push({ ...a, round: c.round, at: now() });
  if (a.notArbitrable) return unsuitable(c, svc, a.notArbitrable);
  log(c, 'Preliminary assessment complete: points agreed, points disputed and the scope are set.');
  issueInvoice(c, svc, next, 'Review of documents');
}

function issueInvoice(c, svc, next, label) {
  const docs = c.docs.filter(d => !d.invoiced);
  const q = quote(docs, c.parties.map(p => p.id));
  const inv = { id: uid('i_'), round: c.round, label, next, docIds: docs.map(d => d.id), at: now(), ...q, paid: {} };
  c.invoices.push(inv);
  docs.forEach(d => (d.invoiced = true));
  c.stage = 'fee';
  log(c, `Fee quoted: ${q.currency} ${q.total.toFixed(2)} for ${q.documents} document${q.documents === 1 ? "" : "s"}, split ${c.parties.length} ways.`);
  notifyAll(c, svc, `Your share of the fee for case ${c.ref}`, p => `The fee for this stage is ${q.currency} ${q.total.toFixed(2)}. Your share is ${q.currency} ${q.shares[p.id].toFixed(2)}.`);
  return inv;
}

export const openInvoice = c => c.stage === 'fee' ? c.invoices[c.invoices.length - 1] : null;

// Payment is simulated in the prototype; production calls a payment provider.
export async function pay(c, partyId, svc) {
  expect(c, 'fee');
  const inv = openInvoice(c), p = party(c, partyId);
  if (inv.paid[p.id]) fail('Already paid');
  inv.paid[p.id] = now();
  log(c, `${p.name} paid their share.`, p.id);
  if (c.parties.every(q => inv.paid[q.id])) {
    if (inv.next === 'evidence') openEvidence(c, svc);
    else await decide(c, svc);
  }
  return c;
}

function openEvidence(c, svc) {
  c.stage = 'evidence';
  for (const q of c.parties) q.evidenceDone = false;
  log(c, 'Fee paid. Last call for further documents or evidence.');
  notifyAll(c, svc, `Any further evidence for case ${c.ref}?`, () => 'Before the decision is prepared, do you have any further documents or evidence to provide? Upload them now, or confirm you have nothing further.');
}

export async function confirmNothingFurther(c, partyId, svc) {
  expect(c, 'evidence');
  const p = party(c, partyId);
  p.evidenceDone = true;
  log(c, `${p.name} has nothing further to provide.`, p.id);
  if (c.parties.every(q => q.evidenceDone)) {
    if (c.docs.some(d => !d.invoiced)) issueInvoice(c, svc, 'deciding', 'Review of further evidence');
    else await decide(c, svc);
  }
  return c;
}

async function decide(c, svc) {
  c.stage = 'deciding';
  log(c, 'All material received. Preparing the decision.');
  const d = await svc.analysis.decide(c, c.round);
  if (d.notArbitrable) return unsuitable(c, svc, d.notArbitrable);
  c.decisions.push({ ...d, round: c.round, at: now() });
  c.stage = appealsLeft(c) > 0 ? 'decided' : 'final';
  log(c, c.round ? `Decision on appeal ${c.round} issued.` : 'Decision issued.');
  notifyAll(c, svc, `Decision issued for case ${c.ref}`, () => c.stage === 'final'
    ? 'The final decision has been issued. No appeals remain.'
    : `The decision has been issued with full reasons. You may appeal (${appealsLeft(c)} appeals remain).`);
}

// The engine found the dispute cannot be arbitrated: stop, charge nothing more.
function unsuitable(c, svc, { reason, forum }) {
  c.stage = 'unsuitable'; c.unsuitable = { reason, forum: forum || '' };
  log(c, `This dispute cannot be arbitrated: ${reason}`);
  notifyAll(c, svc, `Case ${c.ref} cannot be arbitrated`, () => `${reason}${forum ? ` Suggested forum: ${forum}.` : ''}`);
}

export const appealsLeft = c => CONFIG.maxAppeals - c.appeals.length;

export function startAppeal(c, partyId, { grounds }, svc) {
  expect(c, 'decided');
  const p = party(c, partyId);
  if (appealsLeft(c) <= 0) fail('No appeals remain');
  if (!grounds?.trim()) fail('Give the grounds for the appeal');
  c.round += 1;
  c.appeals.push({ round: c.round, partyId: p.id, grounds: grounds.trim(), at: now(), submittedAt: null });
  c.stage = 'appeal';
  log(c, `${p.name} lodged appeal ${c.round} of ${CONFIG.maxAppeals}.`, p.id);
  notifyAll(c, svc, `Appeal lodged in case ${c.ref}`, () => `${p.name} has appealed. Grounds: ${grounds.trim()}`, p.id);
  return c;
}

export const currentAppeal = c => c.appeals[c.appeals.length - 1];

// The appellant must add new documents or evidence before submitting.
export async function submitAppeal(c, partyId, svc) {
  expect(c, 'appeal');
  const ap = currentAppeal(c);
  if (ap.partyId !== partyId) fail('Only the appellant submits the appeal');
  if (!c.docs.some(d => d.round === c.round && d.partyId === partyId)) fail('Add at least one new document or piece of evidence');
  ap.submittedAt = now();
  log(c, 'Appeal material submitted. Running the assessment again.', partyId);
  await assessAndQuote(c, svc, 'evidence');
  return c;
}

export function acceptOutcome(c, partyId) {
  expect(c, 'decided');
  const p = party(c, partyId);
  p.accepted = c.round;
  log(c, `${p.name} accepted the decision.`, p.id);
  if (c.parties.every(q => q.accepted === c.round)) { c.stage = 'final'; log(c, 'All parties accepted. The decision is final.'); }
  return c;
}

// Who needs to act now, for the progress view.
export function waitingOn(c) {
  const s = c.stage, P = c.parties;
  if (s === 'invited') return P.filter(p => p.joined === null);
  if (s === 'signing') return P.filter(p => !c.agreement.signatures.some(x => x.partyId === p.id));
  if (s === 'documents') return P.filter(p => !p.docsDone);
  if (s === 'fee') { const i = openInvoice(c); return P.filter(p => !i.paid[p.id]); }
  if (s === 'evidence') return P.filter(p => !p.evidenceDone);
  if (s === 'appeal') return P.filter(p => p.id === currentAppeal(c).partyId);
  if (s === 'decided') return P.filter(p => p.accepted !== c.round);
  return [];
}
