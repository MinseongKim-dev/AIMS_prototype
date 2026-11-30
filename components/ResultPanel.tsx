import FeedbackButtons from './FeedbackButtons';

interface Props {
  label: string;
  answer: string;
  question: string;
  method: 'baseline' | 'rag' | 'cfg';
  highlighted?: boolean;
}

const METHOD_COLOR: Record<string, string> = {
  baseline: 'var(--baseline-bar)',
  rag: 'var(--rag-bar)',
  cfg: 'var(--cfg-bar)',
};

const METHOD_DESC: Record<string, string> = {
  baseline: 'No context',
  rag: 'Retrieval-augmented',
  cfg: 'Classifier-free guidance',
};

export default function ResultPanel({ label, answer, question, method, highlighted }: Props) {
  const color = METHOD_COLOR[method];

  return (
    <div
      style={{
        flex: 1,
        borderLeft: '1px solid var(--border-light)',
        display: 'flex',
        flexDirection: 'column',
        minWidth: 0,
      }}
    >
      {/* Method bar */}
      <div
        style={{
          height: 3,
          background: color,
          opacity: highlighted || method === 'baseline' ? 1 : 0.4,
        }}
      />

      <div style={{ padding: '12px 16px', flex: 1, display: 'flex', flexDirection: 'column' }}>
        {/* Label */}
        <div style={{ marginBottom: 8 }}>
          <div
            style={{
              fontSize: 11,
              fontWeight: 700,
              textTransform: 'uppercase',
              letterSpacing: '0.08em',
              color: highlighted || method === 'baseline' ? color : 'var(--muted-light)',
              marginBottom: 1,
            }}
          >
            {label}
          </div>
          <div style={{ fontSize: 10, color: 'var(--muted-light)' }}>
            {METHOD_DESC[method]}
          </div>
        </div>

        {/* Answer */}
        <div
          style={{
            flex: 1,
            lineHeight: 1.65,
            fontSize: 14,
            color: 'var(--fg)',
            background: highlighted && method !== 'baseline' ? 'var(--accent-xlight)' : 'transparent',
            borderRadius: 4,
            padding: highlighted && method !== 'baseline' ? '8px 10px' : '0',
            marginBottom: 10,
          }}
        >
          {answer}
        </div>

        <FeedbackButtons question={question} answer={answer} method={method} />
      </div>
    </div>
  );
}
