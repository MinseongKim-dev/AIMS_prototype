import InfoPopover from './InfoPopover';

interface Evidence {
  caption: string;
  similarity: number;
}

interface Props {
  evidence: Evidence | null;
  highlights?: string[];        // given for Expert-CFG only
}

export default function EvidencePanel({ evidence, highlights }: Props) {
  if (!evidence) {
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
          — 검색 결과 없음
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
          <InfoPopover
            label="유사도 설명"
            triggerStyle={{ padding: 0, border: 'none', background: 'none', fontSize: 11, color: 'var(--muted)' }}
            trigger={
              <>
                <span style={{ color: 'var(--accent)', fontWeight: 600 }}>{evidence.similarity.toFixed(3)}</span>
                similarity
              </>
            }
          >
            <div style={{ fontWeight: 600, marginBottom: 4 }}>유사도 {evidence.similarity.toFixed(3)}</div>
            <div>검색해 온 지식베이스 항목이 입력한 영상 · 질문과 얼마나 비슷한지를 나타냅니다. 1에 가까울수록 비슷합니다.</div>
            <div>BiomedCLIP 으로 영상 · 질문을 지식베이스의 영상 · 문장과 비교한 값 중 가장 높은 것입니다.</div>
            <div style={{ color: 'var(--muted)' }}>
              답이 맞을 확률이 아닙니다. 높아도 다른 영상의 설명일 수 있으니 캡션 내용을 확인하세요.
            </div>
          </InfoPopover>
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

      {highlights && (
        <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 6, marginTop: 10 }}>
          <span style={{ fontSize: 12, color: 'var(--muted)' }}>강조한 말</span>
          {highlights.length === 0 && <span style={{ fontSize: 12, color: 'var(--muted)' }}>— 강조한 말 없음</span>}
          {highlights.map((text, i) => (
            <span
              key={i}
              style={{
                fontSize: 12,
                background: 'var(--bg-card)',
                border: '1px solid var(--cfg-bar)',
                color: 'var(--cfg-bar)',
                borderRadius: 4,
                padding: '1px 8px',
                overflowWrap: 'anywhere',
              }}
            >
              {text}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
