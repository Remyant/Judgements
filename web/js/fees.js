// Compute-based fee: estimate the compute needed to review the documents,
// add the margin, and split the total equally between the parties.
import { CONFIG } from './config.js';

export function kindOf(doc) {
  const n = (doc.name || '').toLowerCase(), t = doc.type || '';
  if (t === 'application/pdf' || n.endsWith('.pdf')) return 'pdf';
  if (t.startsWith('image/')) return 'image';
  if (/\.(docx?|odt|rtf)$/.test(n)) return 'doc';
  if (t.startsWith('text/') || /\.(txt|md|csv|eml|json)$/.test(n) || doc.text != null) return 'text';
  return 'other';
}

export function estimatePages(doc, cfg = CONFIG) {
  if (doc.pages) return doc.pages;
  const k = kindOf(doc);
  if (k === 'image') return 1;
  if (k === 'text') return Math.max(1, Math.ceil((doc.text ? doc.text.length : doc.size) / cfg.charsPerPage));
  return Math.max(1, Math.ceil((doc.size || 0) / cfg.bytesPerPage[k]));
}

export function estimateCompute(docs, cfg = CONFIG) {
  const pages = docs.reduce((s, d) => s + estimatePages(d, cfg), 0);
  const tokens = pages * cfg.tokensPerPage * cfg.analysisPasses;
  const cost = round2(cfg.baseComputeCost + (tokens / 1e6) * cfg.costPerMillionTokens);
  return { documents: docs.length, pages, tokens, cost };
}

export function quote(docs, partyIds, cfg = CONFIG) {
  const est = estimateCompute(docs, cfg);
  const margin = round2(est.cost * cfg.margin);
  const total = round2(est.cost + margin);
  const cents = Math.round(total * 100), n = partyIds.length;
  const each = Math.floor(cents / n), rest = cents - each * n;
  // Any leftover cent goes to the first party (the one who registered).
  const shares = Object.fromEntries(partyIds.map((id, i) => [id, (each + (i === 0 ? rest : 0)) / 100]));
  return { ...est, margin, total, shares, currency: cfg.currency, marginRate: cfg.margin };
}

export const round2 = x => Math.round(x * 100) / 100;
export const money = (x, c = CONFIG.currency) =>
  new Intl.NumberFormat('en-AU', { style: 'currency', currency: c }).format(x);
