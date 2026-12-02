// Run: npm test
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { STATE_LABEL, backendConfig, backendHeaders, healthState } from './backend.ts';

test('the server address and token come from the environment', () => {
  assert.equal(backendConfig({}), null);
  assert.equal(backendConfig({ AIMS_BACKEND_URL: '  ' }), null);
  assert.deepEqual(backendConfig({ AIMS_BACKEND_URL: 'https://gpu.example.com//' }), { url: 'https://gpu.example.com', token: undefined });
  assert.deepEqual(
    backendConfig({ AIMS_BACKEND_URL: 'http://localhost:8000', AIMS_BACKEND_TOKEN: ' abc ' }),
    { url: 'http://localhost:8000', token: 'abc' },
  );
});

test('the token is sent as a Bearer header only when there is one', () => {
  assert.equal(backendHeaders('abc').Authorization, 'Bearer abc');
  assert.equal('Authorization' in backendHeaders(), false);
  assert.equal(backendHeaders()['Content-Type'], 'application/json');
});

test('the server state shown on the page', () => {
  assert.equal(healthState({ ok: true, ready: true, loading: false, error: null }), 'ready');
  assert.equal(healthState({ ok: true, ready: false, loading: true, error: null }), 'loading');
  assert.equal(healthState({ ok: true, ready: false, loading: false, error: 'OSError: no kb' }), 'error');
  assert.equal(healthState(null), 'loading');
  assert.equal(healthState('<html>'), 'loading');
  for (const state of ['ready', 'loading', 'error', 'down', 'mock']) assert.ok(STATE_LABEL[state]);
});
