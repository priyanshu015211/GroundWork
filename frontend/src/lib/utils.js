export const TERMINAL_STATUSES = new Set(['completed', 'failed', 'cancelled']);
export const isActive = (run) => Boolean(run && !TERMINAL_STATUSES.has(run.status));

export function safeUrl(value) {
  if (typeof value !== 'string') return null;
  try {
    const url = new URL(value);
    if (!['https:', 'http:'].includes(url.protocol) || url.username || url.password) return null;
    const host = url.hostname.toLowerCase();
    if (host === 'localhost' || host.endsWith('.localhost') || host.endsWith('.local') || !host.includes('.')) return null;
    if (/^(127\.|10\.|0\.|169\.254\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)/.test(host)) return null;
    return url.href;
  } catch { return null; }
}

export function percent(value) {
  if (typeof value !== 'number' || !Number.isFinite(value)) return '—';
  return `${Math.round(Math.min(1, Math.max(0, value)) * 100)}%`;
}

export function dateLabel(value, includeTime = false) {
  if (!value) return '—';
  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) return '—';
  return new Intl.DateTimeFormat(undefined, {
    month: 'short', day: 'numeric', ...(includeTime ? { hour: 'numeric', minute: '2-digit' } : {}),
  }).format(date);
}

export function durationLabel(milliseconds) {
  if (!Number.isFinite(milliseconds) || milliseconds < 0) return '—';
  if (milliseconds < 1000) return '< 1s';
  const seconds = Math.round(milliseconds / 1000);
  return seconds >= 60 ? `${Math.floor(seconds / 60)}m ${seconds % 60}s` : `${seconds}s`;
}

export function errorMessage(error) {
  const detail = error?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) return detail.map((item) => {
    const field = (item.loc || []).filter((part) => part !== 'body').join(' ');
    return `${field ? `${field}: ` : ''}${item.msg || 'Invalid value'}`;
  }).join('. ');
  return error?.message || 'Something went wrong. Please try again.';
}

export function exportFilename(topic, format) {
  const slug = String(topic || 'research').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 70) || 'research';
  const ext = { markdown: 'md', html: 'html', json: 'json' }[format] || 'txt';
  return `groundwork-${slug}.${ext}`;
}

export function filterEvidence(claims, sources, query = '', status = 'all', questionId = '') {
  const sourceMap = new Map(sources.map((source) => [source.id, source]));
  const needle = query.trim().toLowerCase();
  return claims.filter((claim) => {
    const source = sourceMap.get(claim.source_id);
    const search = [claim.text, claim.quote, source?.title, source?.domain].join(' ').toLowerCase();
    return (!needle || search.includes(needle)) &&
      (status === 'all' || (status === 'verified' ? claim.evidence_status === 'verified' : claim.evidence_status !== 'verified')) &&
      (!questionId || claim.question_id === questionId);
  });
}

export function graphConnections(run) {
  const questions = new Set((run.questions || []).map((item) => item.id));
  const sources = new Set((run.sources || []).map((item) => item.id));
  return (run.claims || []).flatMap((claim) => [
    ...(questions.has(claim.question_id) ? [{ from: claim.question_id, to: claim.id, type: 'question-claim' }] : []),
    ...(sources.has(claim.source_id) ? [{ from: claim.id, to: claim.source_id, type: 'claim-source' }] : []),
  ]);
}
