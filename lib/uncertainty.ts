// How the uncertainty score is written on screen. The certain / uncertain decision is the backend's `gated`.

export function formatScore(v: number | null): string {
  if (v === null || v === undefined) return '점수 없음';
  return v > 0 && v < 0.01 ? '< 0.01' : v.toFixed(2);
}

export function badgeText(score: number | null, threshold: number, gated: boolean): string {
  if (score === null || score === undefined) return formatScore(null);
  return `${gated ? '불확실' : '확실'} ${formatScore(score)} / 기준 ${formatScore(threshold)}`;
}
