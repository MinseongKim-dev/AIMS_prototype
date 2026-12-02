// Run: npm test
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { casePath, gauge, markText } from './trace.ts';

const evidence = { caption: 'c', similarity: 0.8 };

test('the case follows the run', () => {
  assert.deepEqual(casePath(false, null), { state: 'idle' });
  assert.deepEqual(casePath(true, null), { state: 'running' });
  assert.deepEqual(casePath(true, { uncertainty_score: 2, gated: true, retrieved_evidence: evidence }), { state: 'running' });
  assert.deepEqual(casePath(false, { uncertainty_score: 2, gated: true, retrieved_evidence: evidence }), { state: 'revised' });
});

test('the initial answer is kept when certain, without a knowledge base, or without a score', () => {
  assert.deepEqual(
    casePath(false, { uncertainty_score: 0.3, gated: false, retrieved_evidence: null }),
    { state: 'kept', reason: 'certain' },
  );
  assert.deepEqual(
    casePath(false, { uncertainty_score: 2, gated: true, retrieved_evidence: null }),
    { state: 'kept', reason: 'no-kb' },
  );
  assert.deepEqual(
    casePath(false, { uncertainty_score: null, gated: false, retrieved_evidence: null }),
    { state: 'kept', reason: 'no-score' },
  );
});

test('the gauge puts the threshold mid-bar and keeps the score on the bar', () => {
  assert.deepEqual(gauge(0.75, 1.5), { score: 25, threshold: 50 });
  const high = gauge(6, 1.5);
  assert.ok(high.score > 80 && high.score <= 100 && high.threshold < high.score);
  assert.equal(gauge(null, 1.5).score, null);
  assert.equal(gauge(0, 0).threshold, 0);
});

const caption = 'Bilateral lower lobe consolidation with air bronchograms, consistent with pneumonia.';

test('emphasized phrases are marked in place, case-insensitively', () => {
  const { segments, missing } = markText(caption, ['Air Bronchograms', 'consolidation']);
  assert.deepEqual(missing, []);
  assert.equal(segments.map((s) => s.text).join(''), caption);
  assert.deepEqual(segments.filter((s) => s.hit).map((s) => s.text), ['consolidation', 'air bronchograms']);
});

test('overlapping and absent phrases', () => {
  const { segments, missing } = markText(caption, ['lower lobe consolidation', 'consolidation', 'effusion', ' ']);
  assert.deepEqual(segments.filter((s) => s.hit).map((s) => s.text), ['lower lobe consolidation']);
  assert.deepEqual(missing, ['effusion']);
  assert.deepEqual(markText('', ['x']), { segments: [], missing: ['x'] });
  assert.deepEqual(markText('abc', []), { segments: [{ text: 'abc', hit: false }], missing: [] });
});
