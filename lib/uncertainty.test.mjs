// Run: npm test
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { badgeText, formatScore } from './uncertainty.ts';

test('score formats', () => {
  assert.equal(formatScore(2.14), '2.14');
  assert.equal(formatScore(0.0004), '< 0.01');
  assert.equal(formatScore(0), '0.00');
  assert.equal(formatScore(null), '점수 없음');
});

test('badge follows gated, not a fixed 1.5', () => {
  assert.equal(badgeText(1.2, 1.0, true), '불확실 1.20 / 기준 1.00');
  assert.equal(badgeText(0.83, 1.5, false), '확실 0.83 / 기준 1.50');
  assert.equal(badgeText(null, 1.5, false), '점수 없음');
});
