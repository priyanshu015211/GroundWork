let ownerToken = '';
// Keep API and browser-session cookies on the same origin. Vite proxies /api in dev.
const API_BASE = '';

export function setOwnerToken(value) { ownerToken = value.trim(); }
export function hasOwnerToken() { return Boolean(ownerToken); }

export class ApiError extends Error {
  constructor(message, status, detail) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
  }
}

export async function request(path, { method = 'GET', body, signal, raw = false } = {}) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 20000);
  const abort = () => controller.abort();
  signal?.addEventListener('abort', abort, { once: true });
  if (signal?.aborted) controller.abort();
  try {
    const response = await fetch(`${API_BASE}/api${path}`, {
      method,
      credentials: 'same-origin',
      headers: { ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}), ...(ownerToken ? { 'X-GroundWork-Token': ownerToken } : {}) },
      ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
      signal: controller.signal,
    });
    if (!response.ok) {
      let payload;
      try { payload = await response.json(); } catch { payload = {}; }
      throw new ApiError(`Request failed (${response.status}).`, response.status, payload.detail);
    }
    if (raw) return response;
    return response.status === 204 ? null : response.json();
  } catch (error) {
    if (error instanceof ApiError || signal?.aborted) throw error;
    if (error.name === 'AbortError') throw new ApiError('The server took too long to respond. Please try again.', 408);
    throw new ApiError('Could not reach the research server. Check that the backend is running, then retry.', 0);
  } finally {
    clearTimeout(timeout);
    signal?.removeEventListener('abort', abort);
  }
}

export const api = {
  health: () => request('/health'),
  examples: () => request('/examples'),
  runs: () => request('/runs'),
  run: (id, signal) => request(`/runs/${encodeURIComponent(id)}`, { signal }),
  create: (body) => request('/runs', { method: 'POST', body }),
  cancel: (id) => request(`/runs/${encodeURIComponent(id)}/cancel`, { method: 'POST' }),
  delete: (id) => request(`/runs/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  audit: (id, { download = false } = {}) => request(`/runs/${encodeURIComponent(id)}/audit${download ? '?download=true' : ''}`, { raw: download }),
  challenge: (id, { download = false } = {}) => request(`/runs/${encodeURIComponent(id)}/challenge${download ? '?download=true' : ''}`, { raw: download }),
  startChallenge: (id, body) => request(`/runs/${encodeURIComponent(id)}/challenge`, { method: 'POST', body }),
  benchmark: ({ download = false } = {}) => request(`/benchmark${download ? '?download=true' : ''}`, { raw: download }),
  benchmarkReviewTemplate: () => request('/benchmark/review-template', { raw: true }),
  benchmarkRuns: () => request('/benchmark/runs'),
  evaluate: () => request('/evaluation'),
  export: (id, format) => request(`/runs/${encodeURIComponent(id)}/export?format=${encodeURIComponent(format)}`, { raw: true }),
};
