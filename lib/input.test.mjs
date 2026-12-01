// Run: npm test
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { EXAMPLES, MAX_IMAGE_BYTES, blockedReason, fileProblem, hasKorean } from './input.ts';

test('only images up to 3MB are accepted', () => {
  assert.equal(MAX_IMAGE_BYTES, 3 * 1024 * 1024);
  assert.equal(fileProblem('image/png', MAX_IMAGE_BYTES), null);
  assert.match(fileProblem('application/pdf', 10), /영상 파일/);
  assert.match(fileProblem('', 10), /영상 파일/);
  assert.match(fileProblem('image/png', MAX_IMAGE_BYTES + 1), /3MB/);
});

test('analysis needs an image and a question', () => {
  assert.equal(blockedReason(false, 'Q?'), '영상을 먼저 올리세요');
  assert.equal(blockedReason(true, '   '), '질문을 입력하세요');
  assert.equal(blockedReason(true, 'Q?'), null);
});

test('Korean in the question is noticed', () => {
  assert.ok(hasKorean('심장이 큰가요?') && hasKorean('ㅇㅇ') && !hasKorean('Is the heart enlarged?'));
});

test('three English examples per dataset', () => {
  for (const list of [EXAMPLES.vqarad, EXAMPLES.slake]) {
    assert.equal(list.length, 3);
    assert.ok(list.every((q) => q.endsWith('?') && !hasKorean(q)));
  }
});
