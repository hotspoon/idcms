import assert from 'node:assert/strict';
import test from 'node:test';
import { signIn, resume, signOut, AuthError } from '../src/auth.ts';

const actor = { id: 'synthetic', username: 'collector-a', roles: ['COLLECTOR'], team_ids: [] };

test('login and me use correct API, credentials and bearer without persistent storage', async () => {
  const calls = [];
  const session = await signIn('collector-a', 'fixture-password', async (url, options) => {
    calls.push([url, options]);
    return Response.json(url.endsWith('/me') ? actor : { access_token: 'fixture-access' });
  });
  assert.deepEqual(session, { access: 'fixture-access', actor });
  assert.equal(calls[0][0], '/api/v1/auth/login');
  assert.equal(calls[0][1].headers['X-IDCMS-CSRF'], '1');
  assert.equal(calls[0][1].credentials, 'same-origin');
  assert.equal(calls[1][1].headers.Authorization, 'Bearer fixture-access');
});

test('refresh uses cookie and custom header; logout includes bearer', async () => {
  await resume(async (url, options) => {
    if (url.endsWith('/refresh')) {
      assert.equal(options.headers['X-IDCMS-CSRF'], '1');
      assert.equal(options.body, undefined);
      return Response.json({ access_token: 'fixture-access' });
    }
    return Response.json(actor);
  });
  await signOut('fixture-access', async (url, options) => {
    assert.equal(url, '/api/v1/auth/logout');
    assert.equal(options.headers.Authorization, 'Bearer fixture-access');
    return new Response(null, { status: 204 });
  });
});

test('invalid login is rejected before me', async () => {
  await assert.rejects(
    signIn('unknown', 'fixture-password', async () => new Response(null, { status: 401 })),
    (error) => error instanceof AuthError && error.status === 401,
  );
});

test('malformed identity response does not create a signed-in UI session', async () => {
  await assert.rejects(signIn('collector-a', 'fixture-password', async (url) =>
    Response.json(url.endsWith('/me') ? { username: 'collector-a' } : { access_token: 'fixture-access' }),
  ), /Invalid identity response/);
});
