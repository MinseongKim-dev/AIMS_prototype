import InfoPopover from './InfoPopover';
import { badgeText, formatScore } from '../lib/uncertainty';

interface Props {
  score: number | null;
  threshold: number;
  gated: boolean;
}

export default function ConfidenceBadge({ score, threshold, gated }: Props) {
  const missing = score === null || score === undefined;
  const tone = missing ? 'var(--muted)' : gated ? 'var(--uncertain)' : 'var(--certain)';

  return (
    <InfoPopover
      label="불확실성 점수 설명"
      triggerStyle={{
        padding: '3px 10px',
        borderRadius: 20,
        border: `1px solid ${missing ? 'var(--border)' : gated ? '#fde68a' : '#a7f3d0'}`,
        background: missing ? 'var(--surface)' : gated ? 'var(--uncertain-bg)' : 'var(--certain-bg)',
        fontSize: 12,
        fontWeight: 500,
        color: tone,
      }}
      trigger={
        <>
          <span style={{ width: 6, height: 6, borderRadius: '50%', background: tone, flexShrink: 0 }} />
          {badgeText(score, threshold, gated)}
        </>
      }
    >
      <div style={{ fontWeight: 600, marginBottom: 4 }}>
        {missing
          ? '불확실성 점수 없음'
          : `불확실성 점수 ${formatScore(score)} (기준 ${formatScore(threshold)})`}
      </div>
      <div>모델이 답을 만들 때 얼마나 망설였는지를 나타냅니다. 높을수록 불확실합니다.</div>
      <div>기준 이상이면 유사 사례를 검색해 w-RAG · Expert-CFG 답을 만듭니다.</div>
      <div style={{ color: 'var(--muted)' }}>점수가 낮아도 정답이라는 뜻은 아닙니다.</div>
    </InfoPopover>
  );
}
