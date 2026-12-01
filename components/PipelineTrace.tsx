'use client';

import { ReactNode, useState } from 'react';
import { shownHighlights } from '../lib/highlights';
import { StepState, gauge, traceStates } from '../lib/trace';
import { formatScore } from '../lib/uncertainty';

interface Outcome {
  baseline_answer: string;
  uncertainty_score: number | null;
  threshold: number;
  gated: boolean;
  retrieved_evidence: { caption: string; similarity: number; source?: string } | null;
  highlights?: string[];
  cfg_applied?: boolean;
}

interface Props {
  loading: boolean;
  result: Outcome | null;
}

const CLAMP_2: React.CSSProperties = {
  display: '-webkit-box',
  WebkitLineClamp: 2,
  WebkitBoxOrient: 'vertical',
  overflow: 'hidden',
  overflowWrap: 'anywhere',
};

export default function PipelineTrace({ loading, result }: Props) {
  const [open, setOpen] = useState(true);
  const states = traceStates(loading, result);
  const skipReason = result && !result.gated ? '확실하여 생략 — Baseline 답을 그대로 씁니다' : '지식베이스가 없어 생략';

  return (
    <section
      aria-label="How it works"
      style={{
        background: 'var(--bg-card)',
        border: '1px solid var(--border)',
        borderRadius: 8,
        boxShadow: 'var(--shadow-sm)',
        padding: '14px 24px 12px',
        marginBottom: 20,
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <span
          style={{ fontSize: 11, fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.08em', color: 'var(--accent)' }}
        >
          How It Works
        </span>
        <span style={{ fontSize: 12, color: 'var(--muted)' }}>
          {result ? '이번 답이 거친 경로' : loading ? '분석 중' : '분석하면 각 단계의 실제 값이 표시됩니다'}
        </span>
        <div style={{ flex: 1, height: 1, background: 'var(--border-light)' }} />
        <button
          type="button"
          onClick={() => setOpen(!open)}
          aria-expanded={open}
          style={{
            border: 'none',
            background: 'none',
            padding: '2px 4px',
            fontFamily: 'inherit',
            fontSize: 12,
            color: 'var(--muted)',
            cursor: 'pointer',
          }}
        >
          {open ? '접기 ▴' : '펼치기 ▾'}
        </button>
      </div>

      {open && (
        <>
          <ol className="trace-grid" style={{ listStyle: 'none', margin: '12px 0 0', padding: 0 }}>
            <Step n={1} title="Baseline 답변" color="var(--baseline-bar)" state={states[0]}
              idle="영상과 질문만으로 Phi-3.5V(LoRA)가 먼저 답합니다.">
              {result && <div style={CLAMP_2}>{result.baseline_answer}</div>}
            </Step>

            <Step n={2} title="불확실성 측정" color={result?.gated ? 'var(--uncertain)' : 'var(--certain)'} state={states[1]}
              idle="답의 엔트로피 H 를 잽니다. 기준 τ(평가 세트 상위 5% 경계) 이상이면 ③④ 를 실행합니다.">
              {result && <Gauge score={result.uncertainty_score} threshold={result.threshold} gated={result.gated} />}
            </Step>

            <Step n={3} title="근거 검색" color="var(--rag-bar)" state={states[2]} skipped={skipReason}
              idle="BiomedCLIP 으로 지식베이스(PEIR · VQA-RAD train)에서 가장 비슷한 사례 1건을 찾아 w-RAG 답을 만듭니다.">
              {result?.retrieved_evidence && (
                <>
                  <div style={{ ...CLAMP_2, fontStyle: 'italic' }}>&ldquo;{result.retrieved_evidence.caption}&rdquo;</div>
                  <div style={{ marginTop: 4, fontSize: 11, color: 'var(--muted)' }}>
                    유사도 {result.retrieved_evidence.similarity.toFixed(3)}
                    {result.retrieved_evidence.source && ` · ${result.retrieved_evidence.source}`}
                  </div>
                </>
              )}
            </Step>

            <Step n={4} title="Expert-CFG" color="var(--cfg-bar)" state={states[3]} skipped={skipReason}
              idle="근거에서 질문과 관련된 말을 강조(guidance)해 답을 다시 만듭니다.">
              {result && <Highlights items={shownHighlights(result)} />}
            </Step>
          </ol>
          <div style={{ marginTop: 8, fontSize: 10.5, color: 'var(--muted-light)' }}>
            단계 구성 참고: Liang et al., <i>Uncertainty-Driven Expert Control</i>, ICCV 2025
          </div>
        </>
      )}
    </section>
  );
}

interface StepProps {
  n: number;
  title: string;
  color: string;
  state: StepState;
  idle: string;
  skipped?: string;
  children?: ReactNode;
}

function Step({ n, title, color, state, idle, skipped, children }: StepProps) {
  const dim = state === 'skipped';
  return (
    <li
      className={`trace-step${state === 'running' ? ' trace-running' : ''}`}
      style={{
        position: 'relative',
        border: '1px solid var(--border)',
        borderRadius: 6,
        background: dim ? 'var(--surface)' : 'var(--bg-card)',
        minWidth: 0,
        animationDelay: `${(n - 1) * 0.25}s`,
      }}
    >
      <div style={{ height: 3, background: color, opacity: dim ? 0.3 : 1, borderRadius: '6px 6px 0 0' }} />
      <div style={{ padding: '9px 12px 11px', opacity: dim ? 0.55 : 1 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 7, marginBottom: 6 }}>
          <span
            style={{
              width: 18, height: 18, borderRadius: '50%', flexShrink: 0,
              display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
              fontSize: 10.5, fontWeight: 700, color: '#fff', background: color,
            }}
          >
            {n}
          </span>
          <span style={{ fontSize: 12.5, fontWeight: 600 }}>{title}</span>
        </div>
        <div style={{ fontSize: 12.5, lineHeight: 1.5, color: state === 'done' ? 'var(--fg)' : 'var(--muted)' }}>
          {state === 'done' ? children : state === 'skipped' ? skipped : idle}
        </div>
      </div>
    </li>
  );
}

function Gauge({ score, threshold, gated }: { score: number | null; threshold: number; gated: boolean }) {
  const pos = gauge(score, threshold);
  const tone = gated ? 'var(--uncertain)' : 'var(--certain)';
  return (
    <>
      <div style={{ position: 'relative', height: 8, borderRadius: 4, background: 'var(--border-light)', margin: '6px 0 4px' }}>
        {pos.score !== null && (
          <div style={{ width: `${pos.score}%`, height: '100%', borderRadius: 4, background: tone }} />
        )}
        <div
          title="기준 τ"
          style={{ position: 'absolute', top: -3, bottom: -3, left: `${pos.threshold}%`, width: 2, background: 'var(--fg)' }}
        />
      </div>
      <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 11, color: 'var(--muted)' }}>
        <span>H {formatScore(score)}</span>
        <span>τ {formatScore(threshold)}</span>
      </div>
      <div style={{ marginTop: 3, fontSize: 12, fontWeight: 600, color: score === null ? 'var(--muted)' : tone }}>
        {score === null ? '점수 없음 → Baseline 유지' : gated ? '불확실 → 근거 검색' : '확실 → Baseline 유지'}
      </div>
    </>
  );
}

function Highlights({ items }: { items: string[] }) {
  if (items.length === 0) return <span style={{ color: 'var(--muted)' }}>강조한 말 없음 — guidance 없이 생성</span>;
  return (
    <span style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}>
      {items.slice(0, 2).map((text, i) => (
        <span
          key={i}
          style={{
            ...CLAMP_2,
            fontSize: 11.5,
            border: '1px solid var(--cfg-bar)',
            color: 'var(--cfg-bar)',
            borderRadius: 4,
            padding: '1px 6px',
          }}
        >
          {text}
        </span>
      ))}
    </span>
  );
}
