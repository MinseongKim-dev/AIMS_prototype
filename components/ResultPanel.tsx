import FeedbackButtons from './FeedbackButtons';

interface Props {
  answer: string;
  dataset: string;
  question: string;
  method: 'baseline' | 'rag' | 'cfg';
  note?: string;
  hidden: boolean;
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

export default function ResultPanel({ answer, dataset, question, method, note, hidden }: Props) {
  const color = METHOD_COLOR[method];

  // Hidden panels stay mounted so each method keeps its own +1 / -1.
  return (
    <div
      style={{
        display: hidden ? 'none' : 'flex',
        flexDirection: 'column',
        minWidth: 0,
        border: '1px solid var(--border)',
        borderRadius: 6,
        overflow: 'hidden',
      }}
    >
      {/* Method bar */}
      <div style={{ height: 3, background: color }} />

      <div style={{ padding: '12px 16px', flex: 1, display: 'flex', flexDirection: 'column' }}>
        <div style={{ fontSize: 11, color: 'var(--muted-light)', marginBottom: 8 }}>
          {METHOD_DESC[method]}
        </div>

        {/* Answer */}
        <div
          style={{
            minHeight: 72,
            lineHeight: 1.65,
            fontSize: 15,
            color: 'var(--fg)',
            overflowWrap: 'anywhere',
            marginBottom: 10,
          }}
        >
          {answer}
        </div>

        {note && (
          <div style={{ fontSize: 12, color: 'var(--muted)', marginBottom: 6 }}>{note}</div>
        )}

        <FeedbackButtons dataset={dataset} question={question} answer={answer} method={method} />
      </div>
    </div>
  );
}
