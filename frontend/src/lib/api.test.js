import test from 'node:test';
import assert from 'node:assert/strict';
import { api } from './api.js';

test('Integrity Lab requests a session-scoped report audit', async () => {
  const original = globalThis.fetch;
  const requests = [];
  globalThis.fetch = async (url, options) => {
    requests.push({ url, options });
    return { ok: true, status: 200, json: async () => ({ run_id: 'demo-id' }) };
  };
  try {
    const result = await api.audit('demo-id');
    assert.equal(result.run_id, 'demo-id');
    assert.equal(requests[0].url, '/api/runs/demo-id/audit');
    assert.equal(requests[0].options.credentials, 'same-origin');
    assert.equal(requests[0].options.method, 'GET');
  } finally {
    globalThis.fetch = original;
  }
});

test('Integrity Lab export escapes the run identifier and requests a download', async () => {
  const original = globalThis.fetch;
  const requests = [];
  globalThis.fetch = async (url) => {
    requests.push(url);
    return { ok: true, status: 200 };
  };
  try {
    const value = await api.audit('a/b?bad', { download: true });
    assert.equal(value.status, 200);
    assert.equal(requests[0], '/api/runs/a%2Fb%3Fbad/audit?download=true');
  } finally {
    globalThis.fetch = original;
  }
});
