interface Evidence {
  caption: string;
  similarity: number;
}

interface Props {
  evidence: Evidence | null;
  gated: boolean;
}

export default function EvidencePanel({ evidence, gated }: Props) {
  if (!gated || !evidence) {
    return (
      <div
        style={{
          borderTop: '1px solid var(--border)',
          padding: '8px 14px',
          color: 'var(--muted)',
          fontSize: 13,
        }}
      >
        근거 — 해당 없음 (엔트로피 임계값 미달)
      </div>
    );
  }

  return (
    <div
      style={{
        borderTop: '1px solid var(--border)',
        padding: '8px 14px',
        fontSize: 13,
      }}
    >
      <span style={{ color: 'var(--muted)', marginRight: 8 }}>근거</span>
      <span>&ldquo;{evidence.caption}&rdquo;</span>
      <span style={{ color: 'var(--muted)', marginLeft: 10 }}>
        유사도 {evidence.similarity.toFixed(2)}
      </span>
    </div>
  );
}
