// What the How It Works case card shows for one run: which path the answer took, and the words it emphasized.

export type CasePath =
  | { state: 'idle' }
  | { state: 'running' }
  | { state: 'revised' }                                         // high entropy: retrieved, guided, answer revised
  | { state: 'kept'; reason: 'certain' | 'no-kb' | 'no-score' }; // the initial answer is returned

interface Outcome {
  uncertainty_score: number | null;
  gated: boolean;
  retrieved_evidence: unknown | null;
}

export function casePath(loading: boolean, r: Outcome | null): CasePath {
  if (loading) return { state: 'running' };
  if (!r) return { state: 'idle' };
  if (r.uncertainty_score === null || r.uncertainty_score === undefined) return { state: 'kept', reason: 'no-score' };
  if (!r.gated) return { state: 'kept', reason: 'certain' };
  if (r.retrieved_evidence === null) return { state: 'kept', reason: 'no-kb' };
  return { state: 'revised' };
}

// Positions (0–100) of the score and the threshold on one bar. The bar reaches twice the threshold or past the score.
export function gauge(score: number | null, threshold: number): { score: number | null; threshold: number } {
  const top = Math.max(threshold * 2, (score ?? 0) * 1.15, 1e-6);
  const pct = (v: number) => Math.min(100, Math.max(0, (v / top) * 100));
  return { score: score === null || score === undefined ? null : pct(score), threshold: pct(threshold) };
}

export interface Segment {
  text: string;
  hit: boolean;
}

// Splits text into plain and emphasized parts (case-insensitive, first occurrence, no overlaps).
// Phrases that are not in the text are returned in `missing`.
export function markText(text: string, phrases: string[]): { segments: Segment[]; missing: string[] } {
  const lower = text.toLowerCase();
  const spans: [number, number][] = [];
  const missing: string[] = [];
  for (const raw of phrases) {
    const phrase = raw.trim();
    if (!phrase) continue;
    const needle = phrase.toLowerCase();
    let at = lower.indexOf(needle);
    while (at !== -1 && spans.some(([s, e]) => at < e && at + needle.length > s)) at = lower.indexOf(needle, at + 1);
    if (at === -1) {
      if (!lower.includes(needle)) missing.push(phrase);   // inside an earlier phrase counts as shown
      continue;
    }
    spans.push([at, at + needle.length]);
  }
  spans.sort((a, b) => a[0] - b[0]);
  const segments: Segment[] = [];
  let pos = 0;
  for (const [s, e] of spans) {
    if (s > pos) segments.push({ text: text.slice(pos, s), hit: false });
    segments.push({ text: text.slice(s, e), hit: true });
    pos = e;
  }
  if (pos < text.length) segments.push({ text: text.slice(pos), hit: false });
  return { segments, missing };
}
