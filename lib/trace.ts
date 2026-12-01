// What each step of the pipeline trace shows: before a run, while it runs, and for the answer it made.

export type StepState = 'idle' | 'running' | 'done' | 'skipped';

interface Outcome {
  uncertainty_score: number | null;
  gated: boolean;
  retrieved_evidence: unknown | null;
}

// Baseline, uncertainty, retrieval, Expert-CFG.
export function traceStates(loading: boolean, r: Outcome | null): StepState[] {
  if (loading) return ['running', 'running', 'running', 'running'];
  if (!r) return ['idle', 'idle', 'idle', 'idle'];
  const used = r.gated && r.retrieved_evidence !== null;   // no knowledge base: gated but nothing retrieved
  return ['done', 'done', used ? 'done' : 'skipped', used ? 'done' : 'skipped'];
}

// Positions (0–100) of the score and the threshold on one bar. The bar reaches twice the threshold or past the score.
export function gauge(score: number | null, threshold: number): { score: number | null; threshold: number } {
  const top = Math.max(threshold * 2, (score ?? 0) * 1.15, 1e-6);
  const pct = (v: number) => Math.min(100, Math.max(0, (v / top) * 100));
  return { score: score === null || score === undefined ? null : pct(score), threshold: pct(threshold) };
}
