import { useEffect, useState } from 'react';
import { AuthError } from './auth';
import { CaseHistory } from './CaseHistory';
import { getCase, listCases } from './cases';
import { WorkflowPanel } from './WorkflowPanel';
import type { CasePage, CaseStatus, CaseSummary } from './cases';

const message = (error: unknown) =>
  error instanceof AuthError && error.status === 401
    ? 'Session expired. Refresh your session and retry.'
    : error instanceof AuthError && (error.status === 403 || error.status === 404)
      ? 'This case or queue is no longer available to you.'
      : 'Unable to load cases. Check the backend and retry.';

export function CaseQueue({ access, roles = [] }: { access: string; roles?: string[] }) {
  const [status, setStatus] = useState<CaseStatus>('');
  const [cursor, setCursor] = useState<string | null>(null);
  const [page, setPage] = useState<CasePage | null>(null);
  const [detailId, setDetailId] = useState<string | null>(null);
  const [detail, setDetail] = useState<CaseSummary | null>(null);
  const [error, setError] = useState('');
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    let active = true;
    listCases(access, status, cursor).then(
      result => { if (active) setPage(result); },
      reason => { if (active) setError(message(reason)); },
    );
    return () => { active = false; };
  }, [access, status, cursor, revision]);

  useEffect(() => {
    if (!detailId) return;
    let active = true;
    getCase(access, detailId).then(
      result => { if (active) setDetail(result); },
      reason => { if (active) { setDetailId(null); setError(message(reason)); } },
    );
    return () => { active = false; };
  }, [access, detailId]);

  function reload(nextStatus: CaseStatus, nextCursor: string | null) {
    setPage(null); setDetail(null); setDetailId(null); setError('');
    setStatus(nextStatus); setCursor(nextCursor); setRevision(n => n + 1);
  }

  return (
    <section aria-labelledby="queue-heading">
      <div className="section-heading">
        <div><h1 id="queue-heading">Collection cases</h1><p>Cases visible within your current authorization.</p></div>
        <button className="secondary" onClick={() => reload(status, null)}>Refresh queue</button>
      </div>
      <label htmlFor="case-status">Status </label>
      <select id="case-status" value={status} onChange={e => reload(e.target.value as CaseStatus, null)}>
        <option value="">All</option><option value="OPEN">Open</option><option value="CURED">Cured</option>
      </select>
      {error && <p role="alert" className="notice">{error}</p>}
      {!page && !error && <p role="status">Loading cases…</p>}
      {page && page.items.length === 0 && <p>No visible cases.</p>}
      {page && page.items.length > 0 && <div className="table-scroll">
        <table className="case-table">
          <thead><tr><th>Account</th><th>Team</th><th>Status</th><th>DPD</th><th>Overdue (AED)</th><th>Assignment</th></tr></thead>
          <tbody>{page.items.map(item => <tr key={item.id}>
            <td><button className="case-link" onClick={() => { if (detailId !== item.id) { setDetail(null); setError(''); setDetailId(item.id); } }}>{item.account_ref}</button></td>
            <td>{item.team}</td><td>{item.status}</td><td>{item.dpd}</td><td>{item.overdue_amount}</td><td>{item.assigned ? 'Assigned' : 'Unassigned'}</td>
          </tr>)}</tbody>
        </table>
      </div>}
      {page && <div className="queue-actions">
        {cursor && <button className="secondary" onClick={() => reload(status, null)}>First page</button>}
        {page.next_cursor && <button onClick={() => reload(status, page.next_cursor)}>Next page</button>}
      </div>}
      {detailId && <div className="case-detail">
        <div className="section-heading"><h2>Case detail</h2><button className="secondary" onClick={() => {setDetail(null); setDetailId(null);}}>Close</button></div>
        {!detail ? <p role="status">Loading detail…</p> : <dl>
          <div className="status-row"><dt>Account / customer</dt><dd>{detail.account_ref} / {detail.customer_ref}</dd></div>
          <div className="status-row"><dt>Report date</dt><dd>{detail.report_date}</dd></div>
          <div className="status-row"><dt>Outstanding</dt><dd>{detail.currency} {detail.outstanding_amount}</dd></div>
          <div className="status-row"><dt>Overdue / DPD</dt><dd>{detail.overdue_amount} / {detail.dpd}</dd></div>
          <div className="status-row"><dt>Preferred language</dt><dd>{detail.preferred_language}</dd></div>
          <div className="status-row"><dt>Status</dt><dd>{detail.status}</dd></div>
        </dl>}
        {detail && <CaseHistory key={detail.id} access={access} caseId={detail.id} />}
        {detail && <WorkflowPanel access={access} caseId={detail.id} canPtp={roles.includes('COLLECTOR')} canSettle={roles.includes('TEAM_SUPERVISOR')} />}
      </div>}
    </section>
  );
}
