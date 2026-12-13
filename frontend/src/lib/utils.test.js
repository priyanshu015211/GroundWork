import test from 'node:test';
import assert from 'node:assert/strict';
import { safeUrl, filterEvidence, graphConnections, exportFilename, errorMessage, percent, isActive, durationLabel } from './utils.js';

test('source links reject script/data credentials and private hosts', () => {
  for (const value of ['javascript:alert(1)', 'data:text/html,hi', 'http://localhost/test', 'http://127.0.0.1', 'https://user:secret@example.com', 'http://192.168.1.1', 'http://[::1]/']) assert.equal(safeUrl(value), null);
  assert.equal(safeUrl('https://docs.python.org/3/library/asyncio.html'), 'https://docs.python.org/3/library/asyncio.html');
});
test('evidence filtering combines source search, status and planned question', () => {
  const claims = [{ id: 'c1', text: 'Useful evidence', quote: 'One', source_id: 's1', question_id: 'q1', evidence_status: 'verified' }, { id: 'c2', text: 'Another', quote: 'Two', source_id: 's2', question_id: 'q2', evidence_status: 'unverified' }];
  const sources = [{ id: 's1', title: 'Primary source', domain: 'docs.test' }, { id: 's2', title: 'Secondary source' }];
  assert.deepEqual(filterEvidence(claims, sources, 'primary', 'verified', 'q1').map((x) => x.id), ['c1']);
  assert.equal(filterEvidence(claims, sources, '', 'unverified').length, 1);
  assert.equal(filterEvidence(claims, sources, 'primary', 'all', 'q2').length, 0);
});
test('graph edges represent only present evidence relationships', () => {
  const edges = graphConnections({ questions: [{ id: 'q1' }], sources: [{ id: 's1' }], claims: [{ id: 'c1', question_id: 'q1', source_id: 's1' }, { id: 'c2', question_id: 'missing', source_id: 'missing' }] });
  assert.deepEqual(edges, [{ from: 'q1', to: 'c1', type: 'question-claim' }, { from: 'c1', to: 's1', type: 'claim-source' }]);
});
test('export names cannot contain path traversal or raw HTML', () => {
  assert.equal(exportFilename('../../A <script> / report', 'markdown'), 'groundwork-a-script-report.md');
  assert.equal(exportFilename('', 'json'), 'groundwork-research.json');
});
test('validation errors expose meaningful fields instead of object strings', () => {
  assert.equal(errorMessage({ detail: [{ loc: ['body', 'topic'], msg: 'Field required' }] }), 'topic: Field required');
  assert.equal(errorMessage({ detail: 'Live mode is unavailable.' }), 'Live mode is unavailable.');
});
test('incomplete metrics and states remain honest', () => {
  assert.equal(percent(undefined), '—');
  assert.equal(percent(0), '0%');
  assert.equal(isActive({ status: 'failed' }), false);
  assert.equal(isActive({ status: 'queued' }), true);
  assert.equal(durationLabel(400), '< 1s');
});
