'use client';

import { useEffect, useState } from 'react';
import { Example, ExampleDataset, parseExamples } from '../lib/examples';

interface Props {
  dataset: ExampleDataset;
  selectedId: string | null;
  onPick: (example: Example) => void;
  disabled: boolean;
}

export default function ExamplePicker({ dataset, selectedId, onPick, disabled }: Props) {
  const [examples, setExamples] = useState<Example[]>([]);

  useEffect(() => {
    let live = true;
    fetch('/examples/examples.json')
      .then((res) => (res.ok ? res.json() : []))
      .then((data) => { if (live) setExamples(parseExamples(data)); })
      .catch(() => {});                 // no examples: upload only
    return () => { live = false; };
  }, []);

  const shown = examples.filter((e) => e.dataset === dataset);
  if (shown.length === 0) return null;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
      <span style={{ fontSize: 12, fontWeight: 500, color: 'var(--muted)' }}>
        예시 영상 <span style={{ fontWeight: 400, color: 'var(--muted-light)' }}>· 고르면 영상과 질문이 채워집니다</span>
      </span>
      <div role="group" aria-label="예시 영상" style={{ display: 'flex', gap: 8, overflowX: 'auto', paddingBottom: 4 }}>
        {shown.map((e) => {
          const selected = e.id === selectedId;
          return (
            <button
              key={e.id}
              type="button"
              onClick={() => onPick(e)}
              disabled={disabled}
              aria-pressed={selected}
              aria-label={`예시: ${e.question}`}
              title={e.question}
              style={{
                flexShrink: 0,
                width: 100,
                padding: 0,
                border: `1.5px solid ${selected ? 'var(--accent)' : 'var(--border)'}`,
                borderRadius: 6,
                background: 'var(--bg-card)',
                overflow: 'hidden',
                cursor: disabled ? 'default' : 'pointer',
                fontFamily: 'inherit',
                boxShadow: selected ? '0 0 0 2px var(--accent-light)' : 'none',
              }}
            >
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={`/examples/${e.image}`}
                alt=""
                loading="lazy"
                style={{ display: 'block', width: '100%', height: 70, objectFit: 'cover', background: '#000' }}
              />
              <span
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  gap: 4,
                  padding: '3px 5px',
                  fontSize: 9.5,
                  color: selected ? 'var(--accent)' : 'var(--muted)',
                  whiteSpace: 'nowrap',
                }}
              >
                <span style={{ overflow: 'hidden', textOverflow: 'ellipsis' }}>{e.tag ?? ''}</span>
                <span style={{ fontWeight: 600 }}>{e.answer_type}</span>
              </span>
            </button>
          );
        })}
      </div>
      {dataset === 'slake' && (
        <span style={{ fontSize: 10.5, color: 'var(--muted-light)' }}>
          SLAKE 영상: Liu et al., ISBI 2021 · CC BY 4.0
        </span>
      )}
    </div>
  );
}
