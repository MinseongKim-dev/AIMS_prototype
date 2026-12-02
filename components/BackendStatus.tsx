'use client';

import { useEffect, useState } from 'react';
import { BackendState, STATE_LABEL } from '../lib/backend';

const TONE: Record<BackendState, string> = {
  ready: 'var(--certain)',
  loading: 'var(--uncertain)',
  error: '#b91c1c',
  down: '#b91c1c',
  mock: 'var(--muted)',
};

const RECHECK_MS = 30_000;

// Whether the analysis server can answer, so that nobody meets a bare error on a day the GPU is off.
export default function BackendStatus() {
  const [state, setState] = useState<BackendState | null>(null);

  useEffect(() => {
    let live = true;
    let timer: ReturnType<typeof setTimeout>;
    async function check() {
      let next: BackendState = 'down';
      try {
        const res = await fetch('/api/health');
        if (res.ok) next = (await res.json()).state;
      } catch {
        // the page itself cannot reach its own server: shown as down
      }
      if (!live) return;
      setState(next);
      timer = setTimeout(check, RECHECK_MS);
    }
    check();
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, []);

  if (!state) return null;
  const tone = TONE[state];
  return (
    <span
      role="status"
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: 6,
        fontSize: 11,
        color: tone,
        background: 'var(--surface)',
        border: '1px solid var(--border-light)',
        borderRadius: 20,
        padding: '2px 10px',
        whiteSpace: 'nowrap',
      }}
    >
      <span style={{ width: 6, height: 6, borderRadius: '50%', background: tone, flexShrink: 0 }} />
      {STATE_LABEL[state]}
    </span>
  );
}
