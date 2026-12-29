import React, { useEffect, useState } from 'react';
import { CircleAlert, Check } from 'lucide-react';

const API = import.meta.env.VITE_API_URL || '/api/v1';
const providers = [
  ['gemini', 'Gemini insights', 'Summarize aggregate store metrics.'],
  ['email', 'Email summaries', 'Send a summary to your account email.'],
  ['maps', 'Store location', 'Look up a store address on Google Maps.'],
  ['payments', 'Stripe checkout', 'Open the configured payment checkout.'],
] as const;

async function call(path: string, body?: object) {
  const response = await fetch(API + '/integrations/' + path, {
    method: body === undefined ? 'GET' : 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + localStorage.getItem('rl_token') },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Request failed');
  return data;
}

export default function Integrations() {
  const [status, setStatus] = useState<Record<string, boolean>>({});
  const [address, setAddress] = useState('');
  const [result, setResult] = useState('');
  const [toast, setToast] = useState<{ message: string; error: boolean } | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    call('status').then(setStatus).catch(() => setToast({ message: 'Could not load integrations.', error: true }));
  }, []);
  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(null), 4500);
    return () => window.clearTimeout(timer);
  }, [toast]);
  async function run(path: string, body: object = {}) {
    setBusy(true);
    try {
      const data = await call(path, body);
      if (data.url) {
        const url = new URL(data.url);
        if (url.protocol !== 'https:' || url.hostname !== 'checkout.stripe.com') throw new Error('Invalid checkout URL');
        window.location.assign(url.href);
        return;
      }
      if (data.summary) setResult(data.summary);
      if (data.address) setResult(data.address + ' (' + data.lat + ', ' + data.lng + ')');
      setToast({ message: data.sent ? 'Summary sent to your email.' : 'Request completed.', error: false });
    } catch (error) {
      setToast({ message: error instanceof Error ? error.message : 'Request failed', error: true });
    } finally { setBusy(false); }
  }
  const actions: Record<string, [string, string]> = {
    gemini: ['Generate summary', 'insights'], email: ['Email summary', 'email-summary'],
    maps: ['Find location', 'geocode'], payments: ['Open checkout', 'checkout'],
  };
  return <main className="page">
    <div className="page-title"><div><p className="eyebrow teal">STORE TOOLS</p><h1>External integrations</h1></div></div>
    <div className="metric-grid">{providers.map(([key, title, description]) => <section className="panel" key={key}>
      <h3>{title}</h3><p className="muted">{description}</p>
      <p><span className={status[key] ? 'ok' : 'muted-pill'}>{status[key] ? 'Configured' : 'Not configured'}</span></p>
      {key === 'maps' && <label className="field">Address<input value={address} onChange={e => setAddress(e.target.value)} maxLength={250} /></label>}
      <button className="button soft" disabled={!status[key] || busy || (key === 'maps' && address.trim().length < 5)}
        onClick={() => void run(actions[key][1], key === 'maps' ? { address } : {})}>{actions[key][0]}</button>
    </section>)}</div>
    {result && <section className="panel" aria-live="polite"><h3>Result</h3><p>{result}</p></section>}
    {toast && <div role="status" className={toast.error ? 'form-error' : 'success'} style={{ position: 'fixed', right: 20, bottom: 20, zIndex: 30 }}>
      {toast.error ? <CircleAlert size={16} /> : <Check size={16} />} {toast.message}
    </div>}
  </main>;
}
