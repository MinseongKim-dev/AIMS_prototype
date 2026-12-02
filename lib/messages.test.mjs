// Run: npm test
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { backendProblem, errorMessage, resultNote } from './messages.ts';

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

test('server problems are said in terms the person can act on', () => {
  assert.match(backendProblem(null, 'unreachable'), /연결할 수 없습니다/);
  assert.match(backendProblem(null, 'timeout'), /너무 오래/);
  assert.match(backendProblem(503, 'model is loading'), /1~3분/);
  assert.match(backendProblem(503, 'model failed to load: OSError: no kb'), /불러오지 못했습니다/);
  assert.match(backendProblem(429, 'busy'), /다른 요청/);
  assert.match(backendProblem(413, 'too large'), /3MB/);
  assert.match(backendProblem(401, 'unauthorized'), /관리자/);
});

test('a refused request keeps the server sentence; internal errors do not leak', () => {
  const detail = "dataset 'slake' is not set up; available: vqarad";
  assert.equal(backendProblem(400, detail), detail);
  assert.equal(backendProblem(422, 'bad question'), 'bad question');
  const message = backendProblem(500, 'CUDA out of memory at /opt/aims_basement/phi35cfg/generation.py');
  assert.equal(message, '분석 서버에서 오류가 났습니다 (500)');
  assert.ok(!message.includes('CUDA'));
});
