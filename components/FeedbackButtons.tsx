'use client';

import { useState } from 'react';

interface Props {
  question: string;
  answer: string;
  method: 'baseline' | 'rag' | 'cfg';
}

export default function FeedbackButtons({ question, answer, method }: Props) {
  const [voted, setVoted] = useState<1 | -1 | null>(null);

  async function vote(v: 1 | -1) {
    if (voted !== null) return;
    setVoted(v);
    await fetch('/api/feedback', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, answer, method, vote: v }),
    });
  }

  const btnStyle = (v: 1 | -1): React.CSSProperties => ({
    background: voted === v ? 'var(--surface)' : 'none',
    border: '1px solid var(--border)',
    padding: '1px 8px',
    cursor: voted !== null ? 'default' : 'pointer',
    fontSize: 13,
    color: voted !== null && voted !== v ? 'var(--border)' : 'var(--fg)',
  });

  return (
    <div style={{ display: 'flex', gap: 4, marginTop: 8 }}>
      <button style={btnStyle(1)} onClick={() => vote(1)}>+1</button>
      <button style={btnStyle(-1)} onClick={() => vote(-1)}>−1</button>
    </div>
  );
}
