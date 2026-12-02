import { CSSProperties, ReactNode } from 'react';

// Small pieces shared by the How It Works figures.

export type Tone = 'plain' | 'expert' | 'scaled';

const CHIP: Record<Tone, CSSProperties> = {
  plain: { background: '#f3f5f8', border: '1px solid #d6dde6', color: 'var(--fg)' },
  expert: { background: 'var(--fig-expert-bg)', border: '1px solid #a9d8c3', color: 'var(--fig-expert)' },
  scaled: { background: 'var(--fig-scaled-bg)', border: '1px solid #f3c39d', color: 'var(--fig-scaled)' },
};

export function Chip({ children, tone = 'plain' }: { children: ReactNode; tone?: Tone }) {
  return (
    <span
      style={{
        ...CHIP[tone],
        display: 'inline-block',
        minWidth: 26,
        padding: '1px 6px',
        borderRadius: 3,
        fontSize: 11,
        lineHeight: '17px',
        textAlign: 'center',
        whiteSpace: 'nowrap',
      }}
    >
      {children}
    </span>
  );
}

export function Chips({ items }: { items: [ReactNode, Tone?][] }) {
  return (
    <span style={{ display: 'inline-flex', flexWrap: 'wrap', gap: 3 }}>
      {items.map(([text, tone], i) => <Chip key={i} tone={tone}>{text}</Chip>)}
    </span>
  );
}

// A right-pointing arrow; the figure layouts rotate it on narrow screens.
export function Arrow({ color = '#7b8794', width = 34, dashed = false }: { color?: string; width?: number; dashed?: boolean }) {
  return (
    <svg width={width} height="10" viewBox={`0 0 ${width} 10`} aria-hidden style={{ flexShrink: 0 }}>
      <line x1="0" y1="5" x2={width - 6} y2="5" stroke={color} strokeWidth="1.5" strokeDasharray={dashed ? '3 3' : undefined} />
      <path d={`M${width - 7} 1 L${width} 5 L${width - 7} 9 Z`} fill={color} />
    </svg>
  );
}

export function DownArrow({ color = '#7b8794' }: { color?: string }) {
  return (
    <svg width="10" height="14" viewBox="0 0 10 14" aria-hidden style={{ display: 'block', margin: '2px auto' }}>
      <line x1="5" y1="0" x2="5" y2="9" stroke={color} strokeWidth="1.5" />
      <path d="M1 8 L5 14 L9 8 Z" fill={color} />
    </svg>
  );
}

export function ScanGlyph({ size = 44 }: { size?: number }) {
  return (
    <svg width={size} height={size * 0.75} viewBox="0 0 44 33" aria-hidden style={{ display: 'block' }}>
      <rect width="44" height="33" rx="3" fill="#1d232b" />
      <ellipse cx="22" cy="17" rx="15" ry="11" fill="#58606b" />
      <ellipse cx="22" cy="17" rx="10" ry="7" fill="#8a929c" />
      <circle cx="22" cy="23" r="3" fill="#d6dbe0" />
      <circle cx="16" cy="13" r="2.2" fill="#c4cad1" />
    </svg>
  );
}

export const LABEL: CSSProperties = { fontSize: 12.5, fontWeight: 600, color: 'var(--fg)', marginBottom: 6 };
export const SMALL: CSSProperties = { fontSize: 11, color: 'var(--muted)', lineHeight: 1.45 };
