import { useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { AuthError, resume, signIn, signOut } from './auth';
import type { LocalSession } from './auth';
import { CaseQueue } from './CaseQueue';
import { DataOperations } from './DataOperations';
import { checkHealth } from './health';
import type { HealthResult } from './health';

type Status = HealthResult | 'unchecked' | 'checking';

const labels: Record<Status, string> = {
  unchecked: 'Not checked',
  checking: 'Checking…',
  ok: 'Available',
  unavailable: 'Unavailable',
};

function SystemStatus() {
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
          <p className="footnote">This demo uses synthetic data only and does not connect to a bank.</p>
        </section>

    </>
  );
}

type LoginPageProps = {
  username: string;
  password: string;
  busy: boolean;
  error: string;
  onUsernameChange: (value: string) => void;
  onPasswordChange: (value: string) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
};

function LoginPage({
  username,
  password,
  busy,
  error,
  onUsernameChange,
  onPasswordChange,
  onSubmit,
}: LoginPageProps) {
  return (
    <div className="auth-screen">
      <div className="auth-panel">
        <div className="auth-brand" aria-label="IDCMS">
          <span className="brand-mark">ID</span>
          <span>IDCMS</span>
        </div>
        <span className="eyebrow">Operations console</span>
        <h1 id="login-heading">Sign in to IDCMS</h1>
        <p>Use a synthetic identity created through the local provisioning command.</p>
        <form onSubmit={onSubmit}>
          <label htmlFor="username">Username</label>
          <input
            id="username"
            name="username"
            value={username}
            onChange={event => onUsernameChange(event.target.value)}
            autoComplete="username"
            maxLength={64}
            required
          />
          <label htmlFor="password">Password</label>
          <input
            id="password"
            name="password"
            type="password"
            value={password}
            onChange={event => onPasswordChange(event.target.value)}
            autoComplete="current-password"
            maxLength={128}
            required
          />
          {error && <p className="notice" role="alert">{error}</p>}
          <button disabled={busy} type="submit">{busy ? 'Signing in…' : 'Sign in'}</button>
        </form>
        <p className="auth-footnote">Synthetic local environment · No bank connection</p>
      </div>
    </div>
  );
}


export function App() {
  const [session, setSession] = useState<LocalSession | null>(null);
  const [initializing, setInitializing] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const initialRequest = useRef<Promise<LocalSession> | null>(null);

  useEffect(() => {
    // Reuse the same refresh during React StrictMode's development effect replay.
    initialRequest.current ??= resume();
    let active = true;
    initialRequest.current.then(
      (value) => { if (active) setSession(value); },
      (reason: unknown) => {
        if (active && (!(reason instanceof AuthError) || reason.status !== 401)) {
          setError('Cannot connect to the session service. Check the local backend.');
        }
      },
    ).finally(() => { if (active) { initialRequest.current = null; setInitializing(false); } });
    return () => { active = false; };
  }, []);

  async function login(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      setSession(await signIn(username, password));
    } catch (reason) {
      setError(reason instanceof AuthError && reason.status === 401
        ? 'Invalid username or password.'
        : 'Sign-in unavailable. Check the backend and migrations.');
    } finally {
      setPassword('');
      setBusy(false);
    }
  }

  async function renew() {
    setBusy(true);
    setError('');
    try {
      setSession(await resume());
    } catch (reason) {
      if (reason instanceof AuthError && reason.status === 401) {
        setSession(null);
        setError('Session expired. Sign in again.');
      } else {
        setError('Unable to refresh your session. Try again.');
      }
    } finally {
      setBusy(false);
    }
  }

  async function logout() {
    if (!session) return;
    setBusy(true);
    setError('');
    try {
      await signOut(session.access);
      setSession(null);
    } catch {
      setError('Unable to sign out. Check the connection and retry.');
    } finally {
      setBusy(false);
    }
  }

  if (initializing) {
    return <div className="auth-screen" role="status">Checking session…</div>;
  }

  if (!session) {
    return (
      <LoginPage
        username={username}
        password={password}
        busy={busy}
        error={error}
        onUsernameChange={setUsername}
        onPasswordChange={setPassword}
        onSubmit={login}
      />
    );
  }

  return (
    <div className="app-shell">
      <aside className="sidebar" aria-label="Primary navigation">
        <a className="brand" href="#top" aria-label="IDCMS home"><span className="brand-mark">ID</span><span>IDCMS</span></a>
        <div className="sidebar-label">WORKSPACE</div>
        <nav>
          <a className="nav-item active" href="#overview">Overview</a>
          <a className="nav-item" href="#cases">Collection cases</a>
          {session.actor.roles.includes('DATA_OPERATOR') && <a className="nav-item" href="#operations">Data operations</a>}
          <a className="nav-item" href="#status">System status</a>
        </nav>
        <div className="sidebar-footer">Synthetic environment<br /><strong>Local development</strong></div>
      </aside>
      <div className="app-main" id="top">
        <header className="topbar">
          <div><span className="eyebrow">Operations console</span><strong>IDCMS</strong></div>
          <span className="environment"><span className="environment-dot" /> Local · Synthetic demo</span>
        </header>
        <main>
          <div className="page-heading" id="overview"><span className="eyebrow">Portfolio operations</span><h1>Collection workspace</h1><p>Review authorized cases and monitor the local service boundary.</p></div>
          <section className="content-card" aria-labelledby="identity-heading">
            <div className="section-heading">
              <div>
                <h1 id="identity-heading">Signed in</h1>
                <p>{session.actor.username}</p>
              </div>
              <button disabled={busy} onClick={logout}>Sign out</button>
            </div>
            <dl>
              <div className="status-row"><dt>Roles</dt><dd>{session.actor.roles.join(', ') || 'None'}</dd></div>
              <div className="status-row"><dt>Active team memberships</dt><dd>{session.actor.team_ids.length}</dd></div>
            </dl>
            <button className="secondary" disabled={busy} onClick={renew}>Refresh session</button>
            {error && <p className="notice" role="alert">{error}</p>}
          </section>
        {session.actor.roles.some(role => ['COLLECTOR', 'TEAM_SUPERVISOR', 'AUDITOR'].includes(role)) && <div id="cases"><CaseQueue key={session.access} access={session.access} roles={session.actor.roles} /></div>}
        {session.actor.roles.includes('DATA_OPERATOR') && <DataOperations access={session.access} />}
        <div id="status"><SystemStatus /></div>
      </main>
      </div>
    </div>
  );
}
