import { useState } from 'react';
import type { FormEvent } from 'react';
import { AuthError } from './auth';
import { getCaseHistory } from './cases';
import type { CaseHistory as History } from './cases';

function utcInputNow() {
  return new Date().toISOString().slice(0, 19);
}

export function CaseHistory({ access, caseId }: { access: string; caseId: string }) {
  const [instant, setInstant] = useState(utcInputNow);
  const [result, setResult] = useState<History | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function load(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true); setResult(null); setError('');
    try {
      const asOf = new Date(instant + 'Z').toISOString();
      setResult(await getCaseHistory(access, caseId, asOf));
    } catch (reason) {
      setError(reason instanceof AuthError && reason.status === 422
        ? 'Choose a valid time that is not in the future.'
        : 'History is unavailable. Check your current access and session.');
    } finally {
      setBusy(false);
    }
  }

  return <div className="case-history">
    <h3>Account history</h3>
    <form onSubmit={load} className="history-form">
      <label htmlFor="history-time">As of (UTC)</label>
      <input id="history-time" type="datetime-local" step="1" value={instant} required
        disabled={busy} onChange={event => {setInstant(event.target.value); setResult(null); setError('');}} />
      <button type="submit" disabled={busy}>{busy ? 'Loading…' : 'View history'}</button>
    </form>
    {error && <p className="notice" role="alert">{error}</p>}
    {result && <dl aria-live="polite">
      <div className="status-row"><dt>Account at selected time</dt><dd>{result.account ? [result.account.team, result.account.product_code, result.account.status].join(' · ') : 'No recorded account history'}</dd></div>
      <div className="status-row"><dt>Preferred language</dt><dd>{result.customer?.preferred_language ?? 'No recorded customer history'}</dd></div>
      <div className="status-row"><dt>Verified snapshot</dt><dd>{result.snapshot ? `${result.snapshot.report_date} · revision ${result.snapshot.source_revision}` : 'No recorded snapshot'}</dd></div>
      {result.snapshot && <div className="status-row"><dt>Overdue / DPD</dt><dd>AED {result.snapshot.overdue_amount} / {result.snapshot.dpd}</dd></div>}
    </dl>}
  </div>;
}
