// Run: npm test
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { parseExamples, referenceFor } from './examples.ts';

const ok = {
  id: 'vqarad:11', dataset: 'vqarad', image: 'vqarad/synpic42202.jpg',
  question: 'Is there evidence of an aortic aneurysm?', answer: 'yes', answer_type: 'CLOSED', tag: 'CHEST',
};

test('valid entries are kept, the rest dropped', () => {
  assert.deepEqual(parseExamples([ok]), [ok]);
  assert.deepEqual(parseExamples(null), []);
  assert.deepEqual(parseExamples({}), []);
  assert.deepEqual(parseExamples([{ ...ok, dataset: 'pathvqa' }]), []);
  assert.deepEqual(parseExamples([{ ...ok, answer_type: 'open' }]), []);
  assert.deepEqual(parseExamples([{ ...ok, image: '../secret.jpg' }]), []);
  assert.deepEqual(parseExamples([{ ...ok, question: '  ' }]), []);
  const untagged = { ...ok };
  delete untagged.tag;
  assert.deepEqual(parseExamples([untagged]), [untagged]);
});

test('the reference answer holds only for the unedited question', () => {
  assert.equal(referenceFor(ok, ok.question), ok);
  assert.equal(referenceFor(ok, `  ${ok.question} `), ok);
  assert.equal(referenceFor(ok, 'Is the heart enlarged?'), null);
  assert.equal(referenceFor(null, ok.question), null);
});
