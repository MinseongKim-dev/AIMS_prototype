// Where the analysis server is and how to call it. Server-side only: the token must never reach the browser,
// so it is read from AIMS_BACKEND_TOKEN (never NEXT_PUBLIC_*).

export interface Backend {
  url: string;
  token?: string;
}

export function backendConfig(env: Record<string, string | undefined> = process.env): Backend | null {
  const url = env.AIMS_BACKEND_URL?.trim().replace(/\/+$/, '');
  if (!url) return null;
  return { url, token: env.AIMS_BACKEND_TOKEN?.trim() || undefined };
}

export function backendHeaders(token?: string): Record<string, string> {
  return {
    'Content-Type': 'application/json',
    'ngrok-skip-browser-warning': '1',     // only matters behind an ngrok address: skips its browser warning page
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };
}

// What the page shows about the server. 'mock': no server is configured, answers are examples made without a model.
export type BackendState = 'ready' | 'loading' | 'error' | 'down' | 'mock';

// From the server's own /health answer.
export function healthState(health: unknown): BackendState {
  const h = (health ?? {}) as { ready?: unknown; error?: unknown };
  if (h.ready === true) return 'ready';
  return h.error ? 'error' : 'loading';
}

export const STATE_LABEL: Record<BackendState, string> = {
  ready: '분석 서버 연결됨',
  loading: '모델을 불러오는 중 (1~3분)',
  error: '분석 서버 오류',
  down: '분석 서버 꺼짐',
  mock: '예시 답 (서버 미연결)',
};
