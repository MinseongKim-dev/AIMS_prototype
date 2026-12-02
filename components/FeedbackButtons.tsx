'use client';

import { useState } from 'react';

interface Props {
  dataset: string;
  question: string;
  answer: string;
  method: 'baseline' | 'rag' | 'cfg';
}

export default function FeedbackButtons({ dataset, question, answer, method }: Props) {
  const [voted, setVoted] = useState<1 | -1 | null>(null);
  const [failed, setFailed] = useState(false);

  // A vote that could not be stored is taken back, so that it can be given again.
  async function vote(v: 1 | -1) {
    if (voted !== null) return;
    setVoted(v);
    setFailed(false);
    try {
      const res = await fetch('/api/feedback', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ dataset, question, answer, method, vote: v }),
      });
      if (!res.ok) throw new Error(String(res.status));
    } catch {
      setVoted(null);
      setFailed(true);
    }
  }

  return (
    <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 5, marginTop: 'auto', paddingTop: 8 }}>
      <button
        onClick={() => vote(1)}
        disabled={voted !== null}
        title="적절한 답변"
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: 4,
          padding: '3px 9px',
          borderRadius: 4,
          border: `1px solid ${voted === 1 ? '#a7f3d0' : 'var(--border)'}`,
          background: voted === 1 ? 'var(--certain-bg)' : 'var(--bg-card)',
          color: voted === 1 ? 'var(--certain)' : voted === null ? 'var(--muted)' : 'var(--border)',
          cursor: voted !== null ? 'default' : 'pointer',
          fontSize: 11,
          fontWeight: 500,
          transition: 'all 0.15s',
        }}
      >
        <ThumbIcon up /> 적절
      </button>
      <button
        onClick={() => vote(-1)}
        disabled={voted !== null}
        title="부적절한 답변"
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: 4,
          padding: '3px 9px',
          borderRadius: 4,
          border: `1px solid ${voted === -1 ? '#fecaca' : 'var(--border)'}`,
          background: voted === -1 ? '#fef2f2' : 'var(--bg-card)',
          color: voted === -1 ? '#b91c1c' : voted === null ? 'var(--muted)' : 'var(--border)',
          cursor: voted !== null ? 'default' : 'pointer',
          fontSize: 11,
          fontWeight: 500,
          transition: 'all 0.15s',
        }}
      >
        <ThumbIcon up={false} /> 부적절
      </button>
      {failed && (
        <span role="alert" style={{ fontSize: 11, color: '#b91c1c' }}>
          저장하지 못했습니다. 다시 눌러 주세요
        </span>
      )}
    </div>
  );
}

function ThumbIcon({ up }: { up: boolean }) {
  return (
    <svg width="11" height="11" viewBox="0 0 12 12" fill="none" aria-hidden>
      {up ? (
        <path
          d="M2 10.5h1.5V5.5H2v5zm9-5.5c0-.55-.45-1-1-1H7.1l.47-2.26.02-.22c0-.21-.09-.4-.22-.54L6.8 1 4.05 3.75C3.89 3.91 3.8 4.13 3.8 4.37v4.63c0 .55.45 1 1 1h4c.42 0 .77-.25.93-.62l1.34-3.13c.04-.11.06-.22.06-.35v-.95l-.01-.01L11 5z"
          fill="currentColor"
        />
      ) : (
        <path
          d="M10 1.5H8.5v5H10v-5zm-9 5.5c0 .55.45 1 1 1H4.9l-.47 2.26-.02.22c0 .21.09.4.22.54l.57.48 2.75-2.75c.16-.16.25-.38.25-.62V3.5c0-.55-.45-1-1-1h-4c-.42 0-.77.25-.93.62L1 6.25c-.04.11-.06.22-.06.35v.95l.01.01L1 7z"
          fill="currentColor"
        />
      )}
    </svg>
  );
}
