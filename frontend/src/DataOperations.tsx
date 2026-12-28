import { useCallback, useEffect, useState } from 'react';
import { AuthError } from './auth';
import { listAlerts, listRuns, replayRun, runFixture } from './dataops';
import type { JobRun, OperationalAlert } from './dataops';

type DataOperationsProps = { access: string };

const fixtures = [
  { label: 'Run AFS golden fixture', feed: 'AFS_ACCOUNTS', fixture: 'afs-golden' as const },
  { label: 'Run payment golden fixture', feed: 'PAYMENT_POSTINGS', fixture: 'payment-golden' as const },
  { label: 'Run rejected payment fixture', feed: 'PAYMENT_POSTINGS', fixture: 'payment-rejected' as const },
];

export function DataOperations({ access }: DataOperationsProps) {
  const [runs, setRuns] = useState<JobRun[]>([]);
  const [alerts, setAlerts] = useState<OperationalAlert[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const refresh = useCallback(async () => {
    setBusy(true);
    setError('');
    try {
      const [nextRuns, nextAlerts] = await Promise.all([listRuns(access), listAlerts(access)]);
      setRuns(nextRuns);
      setAlerts(nextAlerts);
    } catch (reason) {
      setError(reason instanceof AuthError && reason.status === 403
        ? 'This identity cannot read data operations.'
        : 'Unable to load job runs.');
    } finally {
      setBusy(false);
    }
  }, [access]);

  useEffect(() => { void refresh(); }, [refresh]);

  async function trigger(feed: string, fixture: (typeof fixtures)[number]['fixture']) {
    setBusy(true);
    setError('');
    try {
      await runFixture(access, feed, fixture);
      await refresh();
    } catch (reason) {
      setError(reason instanceof AuthError && reason.status === 403
        ? 'Only a data operator can run fixtures.'
        : 'Fixture run failed. Review the run result and retry if appropriate.');
      setBusy(false);
    }
  }

  async function replay(run: JobRun) {
    setBusy(true);
    setError('');
    try {
      await replayRun(access, run.id, 'payment-golden', 'Corrected synthetic payment row');
      await refresh();
    } catch {
      setError('Replay failed. Confirm the run is still waiting for review.');
      setBusy(false);
    }
  }

  return (
    <section className="content-card data-operations" id="operations" aria-labelledby="operations-heading">
      <div className="section-heading">
        <div>
          <span className="eyebrow">Controlled fixtures</span>
          <h1 id="operations-heading">Data operations</h1>
          <p>Run the allowlisted synthetic feeds and inspect reconciliation state.</p>
        </div>
        <button className="secondary" disabled={busy} onClick={() => void refresh()}>Refresh runs</button>
      </div>
      <div className="queue-actions fixture-actions">
        {fixtures.map(item => (
          <button key={item.fixture} disabled={busy} onClick={() => void trigger(item.feed, item.fixture)}>
            {item.label}
          </button>
        ))}
      </div>
      {error && <p className="notice" role="alert">{error}</p>}
      {alerts.length > 0 && <div className="alert-list" role="status">
        <strong>Open operational alerts</strong>
        {alerts.slice(0, 5).map(alert => <p key={alert.id} className="notice">{alert.severity} · {alert.message}</p>)}
      </div>}
      {runs.length === 0 && !busy ? <p role="status">No job runs yet.</p> : (
        <div className="table-scroll">
          <table className="case-table">
            <thead><tr><th>Feed</th><th>Business date</th><th>Sequence</th><th>State</th><th>Rows</th><th>Rejects</th><th>Action</th></tr></thead>
            <tbody>{runs.map(run => (
              <tr key={run.id}>
                <td>{run.feed_code}</td>
                <td>{run.business_date}</td>
                <td>{run.sequence_no}</td>
                <td>{run.state}</td>
                <td>{run.observed_count ?? '—'}</td>
                <td>{run.rejected_count ?? '—'}</td>
                <td>{run.feed_code === 'PAYMENT_POSTINGS' && run.state === 'NEEDS_REVIEW' && (
                  <button className="secondary table-action" disabled={busy} onClick={() => void replay(run)}>
                    Replay corrected fixture
                  </button>
                )}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
    </section>
  );
}
