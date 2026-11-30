// Sentences shown on screen that depend on what the backend returned.

// /api/infer answers errors with {"error": ...}, where the value may be the backend's own {"detail": "..."}.
export function errorMessage(body: string, status: number): string {
  let text: unknown = body;
  for (const key of ['error', 'detail']) {
    try {
      const inner = JSON.parse(String(text))?.[key];
      if (typeof inner === 'string') text = inner;
    } catch {
      break;
    }
  }
  const message = String(text).trim();
  return !message || message.startsWith('<') || message.startsWith('{') ? `오류 발생 (${status})` : message;
}

interface Outcome {
  uncertainty_score: number | null;
  gated: boolean;
  note?: string;
}

// Why retrieval did not run (every mode), or the backend's remark about RAG / Expert-CFG (those modes only).
export function resultNote(r: Outcome, mode: 'baseline' | 'rag' | 'cfg'): string | undefined {
  if (r.uncertainty_score === null) return '점수를 계산하지 못해 검색을 쓰지 않았습니다';
  if (!r.gated) return '확신이 충분해 검색을 쓰지 않았습니다';
  return mode === 'baseline' ? undefined : r.note || undefined;
}
