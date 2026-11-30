'use client';

import { useEffect, useRef, useState } from 'react';
import { badgeText, formatScore } from '../lib/uncertainty';

interface Props {
  score: number | null;
  threshold: number;
  gated: boolean;
}

export default function ConfidenceBadge({ score, threshold, gated }: Props) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const missing = score === null || score === undefined;
  const tone = missing ? 'var(--muted)' : gated ? 'var(--uncertain)' : 'var(--certain)';

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false); };
    const onDown = (e: PointerEvent) => {
      if (!root.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener('keydown', onKey);
    document.addEventListener('pointerdown', onDown);
    return () => {
      document.removeEventListener('keydown', onKey);
      document.removeEventListener('pointerdown', onDown);
    };
  }, [open]);

  return (
    <div ref={root} style={{ position: 'relative' }}>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        title="불확실성 점수 설명"
        style={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: 6,
          padding: '3px 10px',
          borderRadius: 20,
          border: `1px solid ${missing ? 'var(--border)' : gated ? '#fde68a' : '#a7f3d0'}`,
          background: missing ? 'var(--surface)' : gated ? 'var(--uncertain-bg)' : 'var(--certain-bg)',
          fontFamily: 'inherit',
          fontSize: 12,
          fontWeight: 500,
          color: tone,
          whiteSpace: 'nowrap',
          cursor: 'pointer',
        }}
      >
        <span style={{ width: 6, height: 6, borderRadius: '50%', background: tone, flexShrink: 0 }} />
        {badgeText(score, threshold, gated)}
        <span aria-hidden>ⓘ</span>
      </button>

      {open && (
        <div
          role="dialog"
          aria-label="불확실성 점수 설명"
          style={{
            position: 'absolute',
            top: 'calc(100% + 8px)',
            right: 0,
            width: 'min(320px, calc(100vw - 48px))',
            zIndex: 10,
            background: 'var(--bg-card)',
            border: '1px solid var(--border)',
            borderRadius: 8,
            boxShadow: '0 8px 24px rgba(15, 23, 42, 0.14)',
            padding: '12px 14px',
            textAlign: 'left',
            fontSize: 12,
            lineHeight: 1.7,
            color: 'var(--fg)',
          }}
        >
          <div style={{ fontWeight: 600, marginBottom: 4 }}>
            {missing
              ? '불확실성 점수 없음'
              : `불확실성 점수 ${formatScore(score)} (기준 ${formatScore(threshold)})`}
          </div>
          <div>모델이 답을 만들 때 얼마나 망설였는지를 나타냅니다. 높을수록 불확실합니다.</div>
          <div>기준 이상이면 유사 사례를 검색해 w-RAG · Expert-CFG 답을 만듭니다.</div>
          <div style={{ color: 'var(--muted)' }}>점수가 낮아도 정답이라는 뜻은 아닙니다.</div>
        </div>
      )}
    </div>
  );
}
