import { useState } from 'react';
import { AuthError } from './auth';
import { createPtp, requestSettlement } from './workflows';

export function WorkflowPanel({ access, caseId, canPtp, canSettle }: { access: string; caseId: string; canPtp: boolean; canSettle: boolean }) {
  const [amount, setAmount] = useState('');
  const [dueDate, setDueDate] = useState('');
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);

  async function submitPtp() {
    setBusy(true); setMessage('');
    try {
      const row = await createPtp(access, caseId, amount, dueDate);
      setMessage(`PTP ${row.status} recorded for AED ${row.amount_aed}.`);
    } catch (error) {
      setMessage(error instanceof AuthError && error.status === 409 ? 'A promise already exists or is invalid.' : 'Unable to record the promise.');
    } finally { setBusy(false); }
  }

  async function submitSettlement() {
    setBusy(true); setMessage('');
    try {
      const row = await requestSettlement(access, caseId, amount);
      setMessage(`Settlement request ${row.status.toLowerCase()}.`);
    } catch (error) {
      setMessage(error instanceof AuthError && error.status === 403 ? 'Settlement permission is not available.' : 'Unable to submit settlement request.');
    } finally { setBusy(false); }
  }

  if (!canPtp && !canSettle) return null;
  return <div className="workflow-panel" aria-label="Collection workflow actions">
    <h3>Collection workflow</h3>
    <div className="workflow-grid">
      <label htmlFor="workflow-amount">Amount (AED)</label>
      <input id="workflow-amount" inputMode="decimal" value={amount} onChange={event => setAmount(event.target.value)} />
      {canPtp && <><label htmlFor="workflow-due">Promise due date</label><input id="workflow-due" type="date" value={dueDate} onChange={event => setDueDate(event.target.value)} /><button disabled={busy || !amount || !dueDate} onClick={submitPtp}>Record promise</button></>}
      {canSettle && <button disabled={busy || !amount} onClick={submitSettlement}>Request settlement</button>}
    </div>
    {message && <p role="status">{message}</p>}
  </div>;
}
