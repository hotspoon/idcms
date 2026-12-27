import assert from 'node:assert/strict';
import test from 'node:test';
import { checkHealth } from '../src/health.ts';

test('returns actual healthy API response', async () => {
  const result = await checkHealth('live', async (url, options) => {
    assert.equal(url, '/api/v1/health/live');
    assert.equal(options.cache, 'no-store');
    assert.ok(options.signal);
    return Response.json({ status: 'ok' });
  });
  assert.equal(result, 'ok');
});

test('handles HTTP errors, malformed payloads and network failures', async () => {
  for (const request of [
    async () => new Response('', { status: 503 }),
    async () => Response.json({ status: 'unknown' }),
    async () => new Response('not JSON'),
    async () => { throw new Error('Network failed'); },
  ]) {
    assert.equal(await checkHealth('ready', request), 'unavailable');
  }
});
