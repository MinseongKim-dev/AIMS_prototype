// Run: npm test
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { gauge, traceStates } from './trace.ts';

const evidence = { caption: 'c', similarity: 0.8 };

test('steps follow the run', () => {
  assert.deepEqual(traceStates(false, null), ['idle', 'idle', 'idle', 'idle']);
  assert.deepEqual(traceStates(true, null), ['running', 'running', 'running', 'running']);
  assert.deepEqual(
    traceStates(false, { uncertainty_score: 2, gated: true, retrieved_evidence: evidence }),
    ['done', 'done', 'done', 'done'],
  );
});

test('retrieval and Expert-CFG are skipped when certain or when nothing was retrieved', () => {
  assert.deepEqual(
    traceStates(false, { uncertainty_score: 0.3, gated: false, retrieved_evidence: null }),
    ['done', 'done', 'skipped', 'skipped'],
  );
  assert.deepEqual(
    traceStates(false, { uncertainty_score: 2, gated: true, retrieved_evidence: null }),
    ['done', 'done', 'skipped', 'skipped'],
  );
  assert.deepEqual(
    traceStates(false, { uncertainty_score: null, gated: false, retrieved_evidence: null }),
    ['done', 'done', 'skipped', 'skipped'],
  );
});

test('the gauge puts the threshold mid-bar and keeps the score on the bar', () => {
  assert.deepEqual(gauge(0.75, 1.5), { score: 25, threshold: 50 });
  const high = gauge(6, 1.5);
  assert.ok(high.score > 80 && high.score <= 100 && high.threshold < high.score);
  assert.equal(gauge(null, 1.5).score, null);
  assert.equal(gauge(0, 0).threshold, 0);
});
