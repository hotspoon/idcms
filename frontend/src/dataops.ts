import { AuthError } from './auth.ts';

export type JobRun = {
  id: string;
  feed_code: string;
  source_system: string;
  business_date: string;
  sequence_no: number;
  state: string;
  started_at: string;
  ended_at: string | null;
  expected_count: number | null;
  observed_count: number | null;
  rejected_count: number | null;
};

export type JobRunDetail = JobRun & {
  fingerprint: string;
  parent_run_id: string | null;
  expected_total: string | null;
  observed_total: string | null;
  errors: string[];
};

export type OperationalAlert = {
  id: string;
  run_id: string;
  severity: string;
  code: string;
  message: string;
  created_at: string;
  acknowledged_at: string | null;
};

async function read<T>(path: string, access: string, request: typeof fetch): Promise<T> {
  const response = await request('/api/v1' + path, {
    headers: { Authorization: 'Bearer ' + access },
    cache: 'no-store', credentials: 'same-origin', signal: AbortSignal.timeout(10000),
  });
  if (!response.ok) throw new AuthError(response.status);
  return await response.json() as T;
}

export function listRuns(access: string, request = fetch) {
  return read<JobRun[]>('/job-runs?limit=25', access, request);
}

export function getRun(access: string, id: string, request = fetch) {
  return read<JobRunDetail>('/job-runs/' + encodeURIComponent(id), access, request);
}

export function listAlerts(access: string, request = fetch) {
  return read<OperationalAlert[]>('/alerts', access, request);
}

export async function runFixture(
  access: string,
  feedCode: string,
  fixture: 'afs-golden' | 'payment-golden' | 'payment-rejected',
  request = fetch,
) {
  const response = await request('/api/v1/feeds/' + encodeURIComponent(feedCode) + '/runs', {
    method: 'POST',
    headers: {
      Authorization: 'Bearer ' + access,
      'Content-Type': 'application/json',
      'X-IDCMS-CSRF': '1',
      'Idempotency-Key': crypto.randomUUID(),
    },
    credentials: 'same-origin', cache: 'no-store', signal: AbortSignal.timeout(10000),
    body: JSON.stringify({ fixture }),
  });
  if (!response.ok) throw new AuthError(response.status);
  return await response.json() as JobRunDetail;
}

export async function replayRun(
  access: string,
  runId: string,
  fixture: 'payment-golden',
  reason: string,
  request = fetch,
) {
  const response = await request('/api/v1/job-runs/' + encodeURIComponent(runId) + '/replay', {
    method: 'POST',
    headers: {
      Authorization: 'Bearer ' + access,
      'Content-Type': 'application/json',
      'X-IDCMS-CSRF': '1',
      'Idempotency-Key': crypto.randomUUID(),
    },
    credentials: 'same-origin', cache: 'no-store', signal: AbortSignal.timeout(10000),
    body: JSON.stringify({ fixture, reason }),
  });
  if (!response.ok) throw new AuthError(response.status);
  return await response.json() as JobRunDetail;
}
