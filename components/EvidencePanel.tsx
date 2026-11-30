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
          borderTop: '1px solid var(--border-light)',
          padding: '10px 16px',
          display: 'flex',
          alignItems: 'center',
          gap: 8,
        }}
      >
        <span
          style={{
            fontSize: 10,
            fontWeight: 600,
            textTransform: 'uppercase',
            letterSpacing: '0.08em',
            color: 'var(--muted-light)',
          }}
        >
          Retrieved Evidence
        </span>
        <span style={{ fontSize: 12, color: 'var(--muted-light)' }}>
          — 엔트로피 임계값 미달, RAG 미적용
        </span>
      </div>
    );
  }

  const pct = Math.round(evidence.similarity * 100);

  return (
    <div
      style={{
        borderTop: '1px solid var(--border-light)',
        padding: '12px 16px',
        background: 'var(--accent-xlight)',
      }}
    >
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          marginBottom: 8,
        }}
      >
        <span
          style={{
            fontSize: 10,
            fontWeight: 600,
            textTransform: 'uppercase',
            letterSpacing: '0.08em',
            color: 'var(--accent)',
          }}
        >
          Retrieved Evidence
        </span>

        {/* Similarity bar */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <div
            style={{
              width: 80,
              height: 4,
              borderRadius: 2,
              background: 'var(--border)',
              overflow: 'hidden',
            }}
          >
            <div
              style={{
                width: `${pct}%`,
                height: '100%',
                background: 'var(--accent-mid)',
                borderRadius: 2,
              }}
            />
          </div>
          <span style={{ fontSize: 11, color: 'var(--accent)', fontWeight: 600 }}>
            {evidence.similarity.toFixed(3)}
          </span>
          <span style={{ fontSize: 11, color: 'var(--muted)' }}>similarity</span>
        </div>
      </div>

      <div
        style={{
          fontSize: 13,
          lineHeight: 1.6,
          color: 'var(--fg)',
          fontStyle: 'italic',
          borderLeft: '2px solid var(--accent-mid)',
          paddingLeft: 10,
        }}
      >
        &ldquo;{evidence.caption}&rdquo;
      </div>
    </div>
  );
}
