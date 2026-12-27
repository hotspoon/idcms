import { useState } from 'react';
import { checkHealth } from './health';
import type { HealthResult } from './health';

type Status = HealthResult | 'unchecked' | 'checking';

const labels: Record<Status, string> = {
  unchecked: 'Not checked',
  checking: 'Checking…',
  ok: 'Available',
  unavailable: 'Unavailable',
};

export function App() {
  const [live, setLive] = useState<Status>('unchecked');
  const [ready, setReady] = useState<Status>('unchecked');
  const checking = live === 'checking' || ready === 'checking';

  async function refresh() {
    setLive('checking');
    setReady('checking');
    const [liveResult, readyResult] = await Promise.all([
      checkHealth('live'),
      checkHealth('ready'),
    ]);
    setLive(liveResult);
    setReady(readyResult);
  }

  return (
    <>
      <header>
        <div className="brand">IDCMS</div>
        <span className="environment">Local · Synthetic demo</span>
      </header>
      <main>
        <section aria-labelledby="status-heading">
          <div className="section-heading">
            <div>
              <h1 id="status-heading">System status</h1>
              <p>Check the API and offline database before using the application.</p>
            </div>
            <button onClick={refresh} disabled={checking}>
              {checking ? 'Checking…' : 'Check connection'}
            </button>
          </div>
          <dl aria-live="polite" aria-busy={checking}>
            <div className="status-row">
              <div><dt>API liveness</dt><dd>Application process</dd></div>
              <dd className={'status ' + live}>{labels[live]}</dd>
            </div>
            <div className="status-row">
              <div><dt>Database readiness</dt><dd>Offline SQLite connection</dd></div>
              <dd className={'status ' + ready}>{labels[ready]}</dd>
            </div>
          </dl>
          {live === 'unavailable' || ready === 'unavailable' ? (
            <p role="alert" className="notice">Check that the local backend is running, then retry.</p>
          ) : null}
          <p className="footnote">This foundation does not contain customer data or connect to a bank.</p>
        </section>
      </main>
    </>
  );
}
