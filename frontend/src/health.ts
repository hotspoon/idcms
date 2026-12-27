export type HealthCheck = 'live' | 'ready';
export type HealthResult = 'ok' | 'unavailable';

export async function checkHealth(
  check: HealthCheck,
  request: typeof fetch = fetch,
): Promise<HealthResult> {
  try {
    const response = await request('/api/v1/health/' + check, {
      cache: 'no-store',
      signal: AbortSignal.timeout(5000),
    });
    if (!response.ok) return 'unavailable';
    const body: unknown = await response.json();
    return typeof body === 'object' &&
      body !== null &&
      'status' in body &&
      body.status === 'ok'
      ? 'ok'
      : 'unavailable';
  } catch {
    return 'unavailable';
  }
}
