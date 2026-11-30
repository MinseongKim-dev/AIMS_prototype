import FeedbackButtons from './FeedbackButtons';

interface Props {
  label: string;
  answer: string;
  question: string;
  method: 'baseline' | 'rag' | 'cfg';
  highlighted?: boolean;
}

export default function ResultPanel({ label, answer, question, method, highlighted }: Props) {
  return (
    <div
      style={{
        flex: 1,
        borderLeft: '1px solid var(--border)',
        padding: '10px 14px',
        minWidth: 0,
      }}
    >
      <div
        style={{
          fontSize: 11,
          textTransform: 'uppercase',
          letterSpacing: '0.08em',
          marginBottom: 8,
          fontWeight: highlighted ? 600 : 400,
          color: highlighted ? 'var(--fg)' : 'var(--muted)',
        } as React.CSSProperties}
      >
        {label}
      </div>
      <div style={{ lineHeight: 1.6 }}>{answer}</div>
      <FeedbackButtons question={question} answer={answer} method={method} />
    </div>
  );
}
