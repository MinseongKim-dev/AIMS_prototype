interface Props {
  score: number | null;
}

export default function ConfidenceBadge({ score }: Props) {
  if (score === null) return null;

  const certain = score < 1.5;
  return (
    <span
      style={{
        display: 'inline-block',
        padding: '1px 7px',
        border: `1px solid ${certain ? '#555' : 'var(--border)'}`,
        fontSize: 12,
        color: certain ? 'var(--fg)' : 'var(--muted)',
        letterSpacing: '0.03em',
      }}
    >
      {certain ? '확실' : '불확실'}
    </span>
  );
}
