import { AuthError } from './auth.ts';

export type CaseSummary = {
  id: string;
  customer_ref: string;
  account_ref: string;
  team: string;
  status: 'OPEN' | 'CURED';
  report_date: string;
  dpd: number;
  overdue_amount: string;
  outstanding_amount: string;
  currency: 'AED';
  preferred_language: string;
  assigned: boolean;
  version: number;
};
export type CasePage = { items: CaseSummary[]; next_cursor: string | null };
export type CaseStatus = '' | 'OPEN' | 'CURED';

async function read<T>(path: string, access: string, request: typeof fetch): Promise<T> {
  const response = await request('/api/v1/cases' + path, {
    headers: { Authorization: 'Bearer ' + access },
    cache: 'no-store', credentials: 'same-origin', signal: AbortSignal.timeout(10000),
  });
  if (!response.ok) throw new AuthError(response.status);
  return await response.json() as T;
}

export function listCases(access: string, status: CaseStatus = '', cursor: string | null = null, request = fetch) {
  const query = new URLSearchParams({limit: '25'});
  if (status) query.set('status', status);
  if (cursor) query.set('cursor', cursor);
  return read<CasePage>('?' + query.toString(), access, request);
}

export function getCase(access: string, id: string, request = fetch) {
  return read<CaseSummary>('/' + encodeURIComponent(id), access, request);
}

export type CaseHistory = {
  case_id: string;
  as_of: string;
  account: { valid_from: string; valid_to: string | null; team: string; status: string; product_code: string; currency: 'AED' } | null;
  customer: { valid_from: string; valid_to: string | null; preferred_language: string } | null;
  snapshot: { report_date: string; source_revision: number; received_at: string; dpd: number; overdue_amount: string; outstanding_amount: string } | null;
};

export function getCaseHistory(access: string, id: string, asOf: string, request = fetch) {
  const params = new URLSearchParams({ as_of: asOf });
  return read<CaseHistory>('/' + encodeURIComponent(id) + '/history?' + params.toString(), access, request);
}
