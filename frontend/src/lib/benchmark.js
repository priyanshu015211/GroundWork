export const KIND_NAMES = {
  original: 'Untouched quotation',
  reformatted_source: 'Whitespace changed',
  fabricated_quote: 'Fabricated quotation',
  wrong_source: 'Wrong source attribution',
};

export function percent(value) {
  return value === null || value === undefined || !Number.isFinite(Number(value))
    ? 'Not measured' : `${(Number(value) * 100).toFixed(1)}%`;
}

export function inspectCases(cases = [], { kind = 'all', topic = 'all', system = 'groundwork', onlyErrors = false } = {}) {
  return cases.filter((item) => (kind === 'all' || item.kind === kind)
    && (topic === 'all' || item.topic === topic)
    && (!onlyErrors || item.predictions?.[system] !== item.gold));
}

export function classificationCells(confusion = {}) {
  return [
    { key: 'tp', label: 'Valid accepted', count: confusion.tp ?? 0, tone: 'positive' },
    { key: 'fn', label: 'Valid rejected', count: confusion.fn ?? 0, tone: 'negative' },
    { key: 'fp', label: 'Invalid accepted', count: confusion.fp ?? 0, tone: 'negative' },
    { key: 'tn', label: 'Invalid rejected', count: confusion.tn ?? 0, tone: 'positive' },
  ];
}
