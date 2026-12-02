import { NextResponse } from 'next/server';
import { backendConfig, healthState } from '../../../lib/backend';

// Whether the analysis server can answer now. Only a state word leaves this route, never the server's own text.
export async function GET() {
  const backend = backendConfig();
  if (!backend) return NextResponse.json({ state: 'mock' });
  try {
    const res = await fetch(`${backend.url}/health`, { signal: AbortSignal.timeout(5_000) });
    if (!res.ok) return NextResponse.json({ state: 'down' });
    return NextResponse.json({ state: healthState(await res.json()) });
  } catch {
    return NextResponse.json({ state: 'down' });
  }
}
