import assert from 'node:assert/strict';
import * as W from '../js/workflow.js';
import * as svc from '../js/services.js';
import { quote } from '../js/fees.js';

const consent = { privacy: true, training: true };
const mk = (n = 1) => W.createCase({
  claimant: { name: 'Alex Smith', email: 'alex@example.com' },
  respondents: Array.from({ length: n }, (_, i) => ({ name: `Resp ${i}`, email: `r${i}@example.com` })),
  contract: { title: 'Supply agreement', date: '2026-03-01' },
  claim: { summary: 'Goods not delivered', amount: '12000' }, consent,
}, svc);

// Fee: 200% margin means total = 3 x cost, shares sum to total.
{
  const q = quote([{ name: 'a.pdf', size: 600000 }, { name: 'b.txt', text: 'x'.repeat(9000) }], ['a', 'b', 'c']);
  assert.equal(q.pages, 13);
  assert.equal(q.total, Math.round(q.cost * 300) / 100);
  assert.equal(Math.round(Object.values(q.shares).reduce((s, x) => s + x, 0) * 100), Math.round(q.total * 100));
}

// Consent is mandatory.
assert.throws(() => W.createCase({ claimant: { name: 'A', email: 'a@x' }, respondents: [{ name: 'B', email: 'b@x' }], claim: { summary: 's' }, consent: { privacy: true } }, svc));

// Decline path.
{
  const c = mk();
  assert.equal(c.outbox.length, 1);
  W.respond(c, c.parties[1].id, { accept: false }, svc);
  assert.equal(c.stage, 'declined');
}

// Full path with two respondents, a top-up and 10 appeals.
{
  const c = mk(2), [A, B, C] = c.parties;
  assert.throws(() => W.respond(c, B.id, { accept: true, consent: { privacy: true } }, svc));
  W.respond(c, B.id, { accept: true, consent, position: 'Goods were delivered' }, svc);
  assert.equal(c.stage, 'invited');
  W.respond(c, C.id, { accept: true, consent }, svc);
  assert.equal(c.stage, 'signing');
  const h = await svc.sha256(c.agreement.text);
  assert.throws(() => W.sign(c, A.id, { typedName: 'Wrong', agreed: true, hash: h }, svc));
  for (const p of c.parties) W.sign(c, p.id, { typedName: p.name.toUpperCase(), agreed: true, hash: h }, svc);
  assert.equal(c.stage, 'documents');
  W.addDocument(c, A.id, { name: 'contract.pdf', size: 240000, type: 'application/pdf' });
  for (const p of c.parties) await W.markDocsDone(c, p.id, svc);
  assert.equal(c.stage, 'fee');
  assert.equal(c.assessments[0].infoRequests.length, 2);
  const inv = W.openInvoice(c);
  for (const p of c.parties) await W.pay(c, p.id, svc);
  assert.equal(c.stage, 'evidence');
  W.addDocument(c, B.id, { name: 'delivery.txt', text: 'signed docket' });
  await W.confirmNothingFurther(c, A.id, svc);
  await W.confirmNothingFurther(c, B.id, svc);
  await W.confirmNothingFurther(c, C.id, svc);
  assert.equal(c.stage, 'fee', 'new evidence triggers a top-up fee');
  assert.equal(W.openInvoice(c).next, 'deciding');
  assert.notEqual(W.openInvoice(c).id, inv.id);
  for (const p of c.parties) await W.pay(c, p.id, svc);
  assert.equal(c.stage, 'decided');
  assert.equal(c.decisions.length, 1);

  for (let i = 1; i <= 10; i++) {
    W.startAppeal(c, B.id, { grounds: 'New evidence' }, svc);
    await assert.rejects(W.submitAppeal(c, B.id, svc));
    W.addDocument(c, B.id, { name: `appeal${i}.pdf`, size: 100000 });
    await W.submitAppeal(c, B.id, svc);
    assert.equal(c.stage, 'fee');
    for (const p of c.parties) await W.pay(c, p.id, svc);
    for (const p of c.parties) await W.confirmNothingFurther(c, p.id, svc);
    assert.equal(c.stage, i < 10 ? 'decided' : 'final');
  }
  assert.throws(() => W.startAppeal(c, A.id, { grounds: 'x' }, svc));
  assert.equal(c.decisions.length, 11);
  assert.equal(c.invoices.length, 12);
}

// Accepting closes the case.
{
  const c = mk();
  W.respond(c, c.parties[1].id, { accept: true, consent }, svc);
  const h = await svc.sha256(c.agreement.text);
  for (const p of c.parties) W.sign(c, p.id, { typedName: p.name, agreed: true, hash: h }, svc);
  for (const p of c.parties) await W.markDocsDone(c, p.id, svc);
  for (const p of c.parties) await W.pay(c, p.id, svc);
  for (const p of c.parties) await W.confirmNothingFurther(c, p.id, svc);
  for (const p of c.parties) W.acceptOutcome(c, p.id);
  assert.equal(c.stage, 'final');
}
console.log('workflow tests passed');

// Engine says the dispute cannot be arbitrated: stop before any fee.
{
  const c = mk(), s2 = { ...svc, analysis: { ...svc.analysis, assess: async () => ({ agreed: [], disputed: [], scope: '', infoRequests: [], notArbitrable: { reason: 'Criminal matter', forum: 'Police' } }) } };
  W.respond(c, c.parties[1].id, { accept: true, consent }, s2);
  const h = await svc.sha256(c.agreement.text);
  for (const p of c.parties) W.sign(c, p.id, { typedName: p.name, agreed: true, hash: h }, s2);
  for (const p of c.parties) await W.markDocsDone(c, p.id, s2);
  assert.equal(c.stage, 'unsuitable'); assert.equal(c.invoices.length, 0);
}
console.log('unsuitable test passed');
