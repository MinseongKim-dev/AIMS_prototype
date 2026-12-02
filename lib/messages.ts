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

// What the analysis server's problems mean for the person using the page. `status` is the HTTP status the server
// answered with, or null when there was no answer; `detail` is its own text (kept out of the page when it is internal).
export function backendProblem(status: number | null, detail: string): string {
  if (status === null) {
    return detail === 'timeout'
      ? '분석이 너무 오래 걸려 중단했습니다. 잠시 뒤 다시 시도하세요'
      : '분석 서버에 연결할 수 없습니다. 서버가 꺼져 있을 수 있으니 잠시 뒤 다시 시도하거나 관리자에게 알려 주세요';
  }
  const text = detail.toLowerCase();
  if (status === 401) return '분석 서버 설정 오류입니다 (인증 실패). 관리자에게 알려 주세요';
  if (status === 413) return '영상이 너무 큽니다. 3MB 이하로 줄여 올려 주세요';
  if (status === 429) return '다른 요청을 처리하는 중입니다. 잠시 뒤 다시 시도하세요';
  if (status === 503) {
    return text.includes('failed to load')
      ? '분석 서버가 모델을 불러오지 못했습니다. 관리자에게 알려 주세요'
      : '분석 서버가 모델을 불러오는 중입니다. 1~3분 뒤에 다시 시도하세요';
  }
  if (status === 400 || status === 422) return detail;      // the request itself was refused: its sentence says why
  return `분석 서버에서 오류가 났습니다 (${status})`;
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
