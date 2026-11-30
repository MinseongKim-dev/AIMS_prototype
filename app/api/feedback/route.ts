import { NextRequest, NextResponse } from 'next/server';
import { appendFileSync, mkdirSync } from 'fs';
import path from 'path';
import { feedbackRecord } from '../../../lib/feedback';

export async function POST(req: NextRequest) {
  const body = await req.json();
  const entry = feedbackRecord(body, new Date().toISOString());

  if (!entry) {
    return NextResponse.json({ error: 'missing fields' }, { status: 400 });
  }

  const record = JSON.stringify(entry);

  try {
    const dir = path.join(process.cwd(), 'logs');
    mkdirSync(dir, { recursive: true });
    appendFileSync(path.join(dir, 'feedback.jsonl'), record + '\n', 'utf8');
  } catch {
    // Non-fatal: log failure doesn't block the response
  }

  return NextResponse.json({ ok: true });
}
