export type Actor = {
  id: string;
  username: string;
  roles: string[];
  team_ids: string[];
};

export type LocalSession = { access: string; actor: Actor };

export class AuthError extends Error {
  readonly status: number;
  constructor(status: number) {
    super('Authentication request failed');
    this.status = status;
  }
}

async function send(
  path: string, method: 'GET' | 'POST', request: typeof fetch,
  body?: object, access?: string,
): Promise<Response> {
  const headers: Record<string, string> = {};
  if (method === 'POST') headers['X-IDCMS-CSRF'] = '1';
  if (body) headers['Content-Type'] = 'application/json';
  if (access) headers.Authorization = 'Bearer ' + access;
  const response = await request('/api/v1' + path, {
    method, headers, credentials: 'same-origin', cache: 'no-store',
    signal: AbortSignal.timeout(10000),
    ...(body ? { body: JSON.stringify(body) } : {}),
  });
  if (!response.ok) throw new AuthError(response.status);
  return response;
}

async function readActor(access: string, request: typeof fetch): Promise<Actor> {
  const body: unknown = await (await send('/me', 'GET', request, undefined, access)).json();
  if (typeof body !== 'object' || body === null ||
      !('id' in body) || typeof body.id !== 'string' ||
      !('username' in body) || typeof body.username !== 'string' ||
      !('roles' in body) || !Array.isArray(body.roles) ||
      !body.roles.every(role => typeof role === 'string') ||
      !('team_ids' in body) || !Array.isArray(body.team_ids) ||
      !body.team_ids.every(team => typeof team === 'string')) {
    throw new Error('Invalid identity response');
  }
  return { id: body.id, username: body.username, roles: body.roles, team_ids: body.team_ids };
}

async function establish(response: Response, request: typeof fetch): Promise<LocalSession> {
  const body: unknown = await response.json();
  if (typeof body !== 'object' || body === null || !('access_token' in body) ||
      typeof body.access_token !== 'string') throw new Error('Invalid auth response');
  return { access: body.access_token, actor: await readActor(body.access_token, request) };
}

export async function signIn(username: string, password: string, request = fetch) {
  return establish(await send('/auth/login', 'POST', request, { username, password }), request);
}

export async function resume(request = fetch) {
  return establish(await send('/auth/refresh', 'POST', request), request);
}

export async function signOut(access: string, request = fetch) {
  await send('/auth/logout', 'POST', request, undefined, access);
}
