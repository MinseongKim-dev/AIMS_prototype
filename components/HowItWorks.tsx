'use client';

import { ReactNode, useState } from 'react';
import CaseCard, { CaseResult } from './CaseCard';
import MethodDiagram from './MethodDiagram';
import { casePath } from '../lib/trace';

interface Props {
  loading: boolean;
  result: CaseResult | null;
  image: string | null;
  dataset: string;
  question: string;
  reference: string | null;
}

function Part({ title, note, children }: { title: string; note: string; children: ReactNode }) {
  return (
    <div style={{ marginTop: 14 }}>
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'baseline', gap: '2px 8px', marginBottom: 10 }}>
        <span style={{ fontSize: 13, fontWeight: 700, whiteSpace: 'nowrap' }}>{title}</span>
        <span style={{ fontSize: 11.5, color: 'var(--muted)' }}>{note}</span>
      </div>
      {children}
    </div>
  );
}

export default function HowItWorks({ loading, result, image, dataset, question, reference }: Props) {
  const [open, setOpen] = useState(true);
  const path = casePath(loading, result);

  return (
    <section
      aria-label="How it works"
      style={{
        background: 'var(--bg-card)',
        border: '1px solid var(--border)',
        borderRadius: 8,
        boxShadow: 'var(--shadow-sm)',
        padding: '14px 24px 16px',
        marginBottom: 20,
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <span style={{ fontSize: 11, fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.08em', color: 'var(--accent)' }}>
          How It Works
        </span>
        <div style={{ flex: 1, height: 1, background: 'var(--border-light)' }} />
        <button
          type="button"
          onClick={() => setOpen(!open)}
          aria-expanded={open}
          style={{ border: 'none', background: 'none', padding: '2px 4px', fontFamily: 'inherit', fontSize: 12, color: 'var(--muted)', cursor: 'pointer' }}
        >
          {open ? '접기 ▴' : '펼치기 ▾'}
        </button>
      </div>

      {open && (
        <>
          <Part title="방법" note="불확실한 답만 골라 참조와 강조어로 다시 생성합니다">
            <MethodDiagram />
          </Part>
          <Part title="이번 케이스" note={result ? '방금 분석한 답이 지난 경로' : '분석하면 실제 값으로 채워집니다'}>
            <CaseCard path={path} result={result} image={image} dataset={dataset} question={question} reference={reference} />
          </Part>
        </>
      )}
    </section>
  );
}
