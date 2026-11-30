// Run: npm test
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { feedbackRecord } from './feedback.ts';

const body = { question: 'Q?', answer: 'A', method: 'rag', vote: -1, dataset: 'slake' };

test('a vote records which dataset produced the answer', () => {
  assert.deepEqual(feedbackRecord(body, 'T'),
    { ts: 'T', dataset: 'slake', method: 'rag', vote: -1, question: 'Q?', answer: 'A' });
});

test('a vote without dataset, answer or vote is rejected', () => {
  for (const key of ['dataset', 'answer', 'vote']) {
    assert.equal(feedbackRecord({ ...body, [key]: undefined }, 'T'), null, key);
  }
});
