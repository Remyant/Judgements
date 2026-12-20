// Service interfaces the workflow depends on. Each one is a STUB in this
// prototype. Other workstreams replace them without touching the workflow:
//   analysis  -> legal-database connection and decision engine
//   contracts -> arbitration agreement template and privacy policy
//   notifier  -> real email or SMS delivery
// Keep the method names and the shapes of what they return.

const date = iso => new Date(iso).toLocaleDateString('en-AU', { day: 'numeric', month: 'long', year: 'numeric' });
const names = c => c.parties.map(p => p.name);

export const analysis = {
  // Preliminary assessment, run before the fee is quoted.
  // Returns { agreed: string[], disputed: string[], scope: string,
  //           infoRequests: [{ partyId, text }], stub: boolean }
  async assess(c) {
    const claimant = c.parties[0];
    const agreed = [
      `The parties are ${names(c).join(' and ')}.`,
      c.contract.title ? `The dispute concerns "${c.contract.title}"${c.contract.date ? ` dated ${date(c.contract.date)}` : ''}.` : `The dispute is about: ${c.title}.`,
      `All parties signed the Judgingly arbitration agreement and accept its outcome, subject to appeal.`,
    ];
    const disputed = [`${claimant.name} says: ${c.claim.summary}`];
    for (const p of c.parties.slice(1)) if (p.position) disputed.push(`${p.name} says: ${p.position}`);
    const infoRequests = c.parties
      .filter(p => !c.docs.some(d => d.partyId === p.id))
      .map(p => ({ partyId: p.id, text: `${p.name} has not provided any documents. Any agreement, correspondence, receipts or photos about the dispute would help.` }));
    return {
      stub: true, agreed, disputed, infoRequests,
      scope: `Whether ${c.parties.slice(1).map(p => p.name).join(' and ')} is liable to ${claimant.name} in "${c.title}", and if so what remedy is owed to ${claimant.name}, up to the ${c.claim.amount ? 'amount claimed' : 'remedy sought'}. Governing law: ${c.jurisdiction}.`,
    };
  },

  // Full analysis and reasoned outcome.
  // Returns { summary, decision, reasons: [{ heading, text }], authorities: string[], stub }
  async decide(c, round) {
    const docs = c.docs.filter(d => d.round <= round);
    return {
      stub: true,
      summary: `Placeholder outcome. The analysis engine is not connected yet, so no legal analysis was carried out. ${docs.length} documents from ${c.parties.length} parties were received for this ${round ? `appeal (${round} of 10)` : 'hearing'}.`,
      decision: 'No decision has been made. This text shows where the decision will appear.',
      reasons: [
        { heading: 'Issues', text: 'The engine will list each issue in dispute, taken from the scope set in the preliminary assessment.' },
        { heading: 'Evidence considered', text: docs.map(d => `${d.name} (from ${c.parties.find(p => p.id === d.partyId)?.name})`).join('; ') || 'None.' },
        { heading: 'Applicable law', text: `The engine will cite the legislation and cases of ${c.jurisdiction} that apply, from the connected legal databases.` },
        { heading: 'Reasoning', text: 'Each finding will set out the evidence relied on, the rule applied and why the opposing argument was not accepted.' },
      ],
      authorities: [],
    };
  },
};

export const contracts = {
  // Returns { title, version, text, stub }
  arbitrationAgreement(c) {
    const parties = c.parties.map((p, i) => `${i + 1}. ${p.name}${p.org ? ` (${p.org})` : ''}, ${p.email}`).join('\n');
    return {
      stub: true, version: 'draft-0', title: 'Agreement to arbitrate with Judgingly',
      text: `AGREEMENT TO ARBITRATE

DRAFT TEMPLATE. Pending legal review; not for real use.

Case ${c.ref}

Parties
${parties}

1. Dispute. The parties agree to resolve the following dispute through Judgingly: ${c.claim.summary}
   Title: ${c.title}.${c.contract.title ? `\n   Related agreement: "${c.contract.title}"${c.contract.date ? `, dated ${date(c.contract.date)}` : ''}.` : ''}
   Remedy sought: ${c.claim.remedy || 'as stated by the claimant'}${c.claim.amount ? ` (${c.claim.currency} ${c.claim.amount})` : ''}.

2. Governing law. The dispute is decided under the law of ${c.jurisdiction}.

3. Process. Each party may upload documents and evidence. Judgingly will issue a preliminary assessment, quote the fee, invite any further evidence, then issue a written decision with a summary, the decision and detailed reasons.

4. Fees. The fee is the estimated compute cost of reviewing the material plus a 200% margin, split equally between the parties. Each round is quoted before work begins.

5. Appeals. Any party may appeal a decision by giving grounds and new documents or evidence. Up to 10 appeals are allowed in total. The decision on the last appeal is final.

6. Binding effect. The parties agree to be bound by the final decision.

7. Privacy and training. Each party has accepted the Judgingly privacy policy, including use of case material to train and improve Judgingly's models.

8. Electronic signature. The parties agree to sign electronically. Each signature records the signer's typed name, the time, and a fingerprint (SHA-256) of this text.`,
    };
  },

  // Returns { version, sections: [{ heading, text }], stub }
  privacyPolicy() {
    return {
      stub: true, version: 'draft-0',
      sections: [
        { heading: 'This is a draft', text: 'This policy is a placeholder while the final version is reviewed by lawyers. Judgingly is a prototype and is not yet accepting real disputes.' },
        { heading: 'What we collect', text: 'Your name, email address and organisation; the details of your dispute; the documents and evidence you upload; your electronic signature; and payment records.' },
        { heading: 'How we use it', text: 'To run your case: notifying the other parties, preparing the arbitration agreement, assessing the documents, calculating fees and issuing decisions.' },
        { heading: 'Training', text: 'By using Judgingly you agree that case material, including documents, statements and decisions, may be used to train and improve the models that power Judgingly. We remove names and contact details before training.' },
        { heading: 'Sharing', text: 'Everything you upload is shared with the other parties to your dispute. We do not sell your information.' },
        { heading: 'Your choices', text: 'You can ask for a copy of your information or ask us to correct it. Because training is a condition of the service, you cannot use Judgingly without agreeing to it.' },
      ],
    };
  },
};

export const notifier = {
  // Returns the message it "sent". Production replaces this with real delivery.
  send(c, party, subject, body) {
    return { to: party.email, toName: party.name, partyId: party.id, subject, body, at: new Date().toISOString(), simulated: true };
  },
};

export async function sha256(text) {
  try {
    const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text));
    return [...new Uint8Array(buf)].map(b => b.toString(16).padStart(2, '0')).join('');
  } catch {
    let h = 0; for (const ch of text) h = (h * 31 + ch.charCodeAt(0)) | 0;
    return 'fallback-' + (h >>> 0).toString(16);
  }
}
