interface Props {
  score: number | null;
  inline?: boolean;
}

export default function ConfidenceBadge({ score, inline }: Props) {
  if (score === null || score === undefined) return null;

  const certain = score < 1.5;

  return (
    <span
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: 5,
        padding: inline ? '2px 8px' : '3px 10px',
        borderRadius: 20,
        border: `1px solid ${certain ? '#a7f3d0' : '#fde68a'}`,
        background: certain ? 'var(--certain-bg)' : 'var(--uncertain-bg)',
        fontSize: inline ? 11 : 12,
        fontWeight: 500,
        color: certain ? 'var(--certain)' : 'var(--uncertain)',
        letterSpacing: '0.01em',
        whiteSpace: 'nowrap',
      }}
    >
      <span
        style={{
          width: 6,
          height: 6,
          borderRadius: '50%',
          background: certain ? 'var(--certain)' : 'var(--uncertain)',
          flexShrink: 0,
        }}
      />
      {certain ? `확실  H=${score.toFixed(2)}` : `불확실  H=${score.toFixed(2)}`}
    </span>
  );
}
