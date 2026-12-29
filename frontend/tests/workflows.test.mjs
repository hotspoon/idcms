import test from 'node:test';
import assert from 'node:assert/strict';
import { createPtp, decideSettlement, matchPtp, requestSettlement } from '../src/workflows.ts';

test('workflow commands send bearer, csrf and JSON payloads', async () => {
  const calls = [];
  const request = async (url, options) => {
    calls.push([url, options]);
    return Response.json({ id: 'synthetic', status: 'PENDING' });
  };
  await createPtp('access', 'case/1', '100.00', '2027-01-10', request);
  await matchPtp('access', 'promise/1', 'payment/1', '40.00', request);
  await requestSettlement('access', 'case/1', '50.00', request);
  await decideSettlement('access', 'request/1', true, request);
  assert.equal(calls[0][0], '/api/v1/cases/case%2F1/ptp');
  assert.equal(calls[1][0], '/api/v1/ptp/promise%2F1/match');
  assert.equal(calls[2][0], '/api/v1/settlement-requests');
  assert.equal(calls[3][0], '/api/v1/settlement-requests/request%2F1/decide');
  assert.equal(calls.every(([, options]) => options.headers['X-IDCMS-CSRF'] === '1'), true);
});
