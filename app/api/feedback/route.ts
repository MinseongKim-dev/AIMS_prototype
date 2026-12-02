import { NextRequest, NextResponse } from 'next/server';
import { appendFileSync, mkdirSync } from 'fs';
import path from 'path';
import { backendConfig, backendHeaders } from '../../../lib/backend';
import { feedbackRecord } from '../../../lib/feedback';

export async function POST(req: NextRequest) {
  const body = await req.json();
  const entry = feedbackRecord(body, new Date().toISOString());

  if (!entry) {
    return NextResponse.json({ error: 'missing fields' }, { status: 400 });
  }

  // With an analysis server the votes are kept there, on its disk: Vercel's file system cannot be written.
  const backend = backendConfig();
  if (backend) {
    const { dataset, method, vote, question, answer } = entry;
    try {
      const res = await fetch(`${backend.url}/feedback`, {
        method: 'POST',
        headers: backendHeaders(backend.token),
        body: JSON.stringify({ dataset, method, vote, question, answer }),
        signal: AbortSignal.timeout(10_000),
      });
      if (res.ok) return NextResponse.json({ ok: true });
      console.error(`feedback not stored, server answered ${res.status}`);
    } catch (e) {
      console.error('feedback not stored:', e);
    }
    return NextResponse.json({ error: 'feedback not stored' }, { status: 502 });
  }

  // No server (local development): a file next to the project.
  try {
    const dir = path.join(process.cwd(), 'logs');
    mkdirSync(dir, { recursive: true });
    appendFileSync(path.join(dir, 'feedback.jsonl'), JSON.stringify(entry) + '\n', 'utf8');
  } catch (e) {
    console.error('feedback not stored:', e);
    return NextResponse.json({ error: 'feedback not stored' }, { status: 500 });
  }

  return NextResponse.json({ ok: true });
}
