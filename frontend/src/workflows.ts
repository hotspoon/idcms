import { AuthError } from './auth.ts';

export type Ptp = {
  id: string;
  case_id: string;
  collector_id: string;
  amount_aed: string;
  due_date: string;
  status: string;
};

export type Settlement = {
  id: string;
  case_id: string;
  requested_by: string;
  decided_by: string | null;
  amount_aed: string;
  status: string;
};

async function command<T>(path: string, access: string, body: object, request: typeof fetch): Promise<T> {
  const response = await request('/api/v1' + path, {
    method: 'POST',
    headers: {
      Authorization: 'Bearer ' + access,
      'Content-Type': 'application/json',
      'X-IDCMS-CSRF': '1',
    },
    credentials: 'same-origin', cache: 'no-store', signal: AbortSignal.timeout(10000),
    body: JSON.stringify(body),
  });
  if (!response.ok) throw new AuthError(response.status);
  return await response.json() as T;
}

export function createPtp(access: string, caseId: string, amountAed: string, dueDate: string, request = fetch) {
  return command<Ptp>('/cases/' + encodeURIComponent(caseId) + '/ptp', access, { amount_aed: amountAed, due_date: dueDate }, request);
}

export function matchPtp(access: string, promiseId: string, paymentId: string, amountAed: string, request = fetch) {
  return command<Ptp>('/ptp/' + encodeURIComponent(promiseId) + '/match', access, { payment_id: paymentId, amount_aed: amountAed }, request);
}

export function requestSettlement(access: string, caseId: string, amountAed: string, request = fetch) {
  return command<Settlement>('/settlement-requests', access, { case_id: caseId, amount_aed: amountAed }, request);
}

export function decideSettlement(access: string, requestId: string, approve: boolean, request = fetch) {
  return command<Settlement>('/settlement-requests/' + encodeURIComponent(requestId) + '/decide', access, { approve }, request);
}
