import test from 'node:test';
import assert from 'node:assert/strict';
import { classificationCells, inspectCases, KIND_NAMES, percent } from './benchmark.js';
import { api } from './api.js';

test('percentage formatting preserves unknown values rather than fabricating zeroes', () => {
  assert.equal(percent(null), 'Not measured');
  assert.equal(percent(undefined), 'Not measured');
  assert.equal(percent(Number.NaN), 'Not measured');
  assert.equal(percent(0), '0.0%');
  assert.equal(percent(0.875), '87.5%');
});

test('failure explorer filters current system and category without altering cases', () => {
  const cases = [
    { topic: 'Research A', kind: 'original', gold: 'accepted', predictions: { groundwork: 'accepted', id_only: 'rejected' } },
    { topic: 'Research B', kind: 'fabricated_quote', gold: 'rejected', predictions: { groundwork: 'rejected', id_only: 'accepted' } },
  ];
  assert.equal(inspectCases(cases, { system: 'groundwork', onlyErrors: true }).length, 0);
  assert.equal(inspectCases(cases, { system: 'id_only', onlyErrors: true }).length, 2);
  assert.equal(inspectCases(cases, { topic: 'Research A' }).length, 1);
  assert.equal(inspectCases(cases, { kind: 'fabricated_quote' }).length, 1);
  assert.equal(cases[0].gold, 'accepted');
  assert.equal(Object.keys(KIND_NAMES).length, 4);
});

test('confusion matrix counts include zeroes for missing classes', () => {
  const rows = classificationCells({ tp: 12, fp: 3, tn: 6 });
  assert.deepEqual(rows.map((r) => r.count), [12, 0, 3, 6]);
});

test('benchmark routes are read-only except explicit exports', async () => {
  const oldFetch = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (url, options) => {
    calls.push([url, options.method]);
    return { ok: true, status: 200, json: async () => ({}), headers: new Headers() };
  };
  try {
    await api.benchmark();
    await api.benchmarkRuns();
    const exportResponse = await api.benchmark({ download: true });
    const reviewResponse = await api.benchmarkReviewTemplate();
    assert.equal(typeof exportResponse.json, 'function');
    assert.equal(typeof reviewResponse.json, 'function');
    assert.deepEqual(calls, [
      ['/api/benchmark', 'GET'], ['/api/benchmark/runs', 'GET'],
      ['/api/benchmark?download=true', 'GET'], ['/api/benchmark/review-template', 'GET'],
    ]);
  } finally { globalThis.fetch = oldFetch; }
});
