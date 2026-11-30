// Run: npm test
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { errorMessage, resultNote } from './messages.ts';

test('backend error is shown as its sentence, not nested JSON', () => {
  const detail = "dataset 'slake' is not set up; available: vqarad";
  const body = JSON.stringify({ error: JSON.stringify({ detail }) });
  assert.equal(errorMessage(body, 400), detail);
  assert.equal(errorMessage(JSON.stringify({ error: 'question required' }), 400), 'question required');
});

test('unreadable error bodies show the status', () => {
  assert.equal(errorMessage('<!DOCTYPE html><html></html>', 500), '오류 발생 (500)');
  assert.equal(errorMessage('', 502), '오류 발생 (502)');
});

test('note about retrieval is not shown under Baseline', () => {
  const r = { uncertainty_score: 2, gated: true, note: '검색 지식베이스가 없어' };
  assert.equal(resultNote(r, 'baseline'), undefined);
  assert.equal(resultNote(r, 'rag'), r.note);
  assert.equal(resultNote(r, 'cfg'), r.note);
});

test('why retrieval did not run is shown under every mode', () => {
  assert.equal(resultNote({ uncertainty_score: 0.1, gated: false, note: '' }, 'baseline'),
    '확신이 충분해 검색을 쓰지 않았습니다');
  assert.equal(resultNote({ uncertainty_score: null, gated: false }, 'cfg'),
    '점수를 계산하지 못해 검색을 쓰지 않았습니다');
});
