// Run: npm test
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { shownHighlights } from './highlights.ts';
import { createLatest } from './latest.ts';

test('no highlights are listed when the backend applied no guidance', () => {
  assert.deepEqual(shownHighlights({ highlights: ['Pleural effusion'], cfg_applied: false }), []);
});

test('highlights are listed when guidance ran, or the mock says nothing about it', () => {
  assert.deepEqual(shownHighlights({ highlights: ['mass'], cfg_applied: true }), ['mass']);
  assert.deepEqual(shownHighlights({ highlights: ['mass'] }), ['mass']);
  assert.deepEqual(shownHighlights({}), []);
});

test('only the newest ticket is current', () => {
  const next = createLatest();
  const first = next();
  assert.ok(first());
  const second = next();
  assert.ok(!first() && second());
});
