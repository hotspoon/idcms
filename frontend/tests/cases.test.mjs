import test from 'node:test';
import assert from 'node:assert/strict';
import { listCases, getCase } from '../src/cases.ts';

test('case client sends bearer and bounded cursor filter', async () => {
  const page = { items: [], next_cursor: null };
  const result = await listCases('synthetic-token', 'OPEN', 'cursor', async (url, options) => {
    assert.equal(url, '/api/v1/cases?limit=25&status=OPEN&cursor=cursor');
    assert.equal(options.headers.Authorization, 'Bearer synthetic-token');
    assert.equal(options.cache, 'no-store');
    return Response.json(page);
  });
  assert.deepEqual(result, page);
});

test('case detail encodes path and rejects invisible record', async () => {
  await assert.rejects(getCase('synthetic-token', 'a/b', async (url) => {
    assert.equal(url, '/api/v1/cases/a%2Fb');
    return new Response(null, {status: 404});
  }), {status: 404});
});

test('history request carries timestamp and bearer, preserves unknown history', async () => {
  const { getCaseHistory } = await import('../src/cases.ts');
  const result = { account: null, customer: null, snapshot: null };
  const actual = await getCaseHistory('synthetic-token', 'safe/id', '2027-01-04T08:00:00Z', async (url, options) => {
    assert.equal(url, '/api/v1/cases/safe%2Fid/history?as_of=2027-01-04T08%3A00%3A00Z');
    assert.equal(options.headers.Authorization, 'Bearer synthetic-token');
    return Response.json(result);
  });
  assert.deepEqual(actual, result);
});
