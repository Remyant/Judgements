// Judgingly configuration. Every rate here is a PLACEHOLDER until real
// compute costs are measured on the analysis engine.

export const CONFIG = {
  currency: 'AUD',
  maxAppeals: 10,
  // Fee = compute cost x (1 + margin). A 200% margin means price = 3 x cost.
  margin: 2.0,
  // Estimated cost of compute, in `currency`, per million tokens processed.
  costPerMillionTokens: 6.0,
  // Fixed compute for legal research and drafting the reasons, per round.
  baseComputeCost: 4.0,
  // How many times the engine reads the material (extraction, comparison,
  // legal research, reasoning).
  analysisPasses: 4,
  tokensPerPage: 600,
  // Rough page estimates by file type when the text is not read directly.
  bytesPerPage: { pdf: 60000, doc: 25000, image: Infinity, other: 40000 },
  charsPerPage: 3000,
  jurisdictions: ['Australia', 'New Zealand', 'United States', 'Canada', 'European Union'],
  categories: ['Unpaid money or debt', 'Goods or purchase', 'Services or trades', 'Construction', 'Tenancy or property', 'Neighbours', 'Employment or workplace', 'Business or partnership', 'Insurance', 'Family or personal (non-court)', 'Other'],
};
