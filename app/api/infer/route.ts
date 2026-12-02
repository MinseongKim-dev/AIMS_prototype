import { NextRequest, NextResponse } from 'next/server';
import { backendConfig, backendHeaders } from '../../../lib/backend';
import { backendProblem } from '../../../lib/messages';

// Seconds. The Vercel plan decides what is allowed (Settings > Functions); the answer of a question the model is
// unsure about takes three generations, so measure it with docker/smoke.py. The fetch gives up a little earlier.
export const maxDuration = 60;
const BACKEND_TIMEOUT_MS = 55_000;

// Gate of the mock only; the real backend sends its own per-dataset threshold.
const MOCK_THRESHOLD = 1.5;

// Mock responses keyed by rough question category.
// Replace this function body with a real call to the phi35cfg backend when ready.
function mockInfer(question: string) {
  const q = question.toLowerCase();

  const isOpacity = q.includes('opaci') || q.includes('consolid') || q.includes('infiltrat');
  const isFracture = q.includes('fractur') || q.includes('break') || q.includes('crack');
  const isAbnormal = q.includes('abnormal') || q.includes('finding') || q.includes('lesion');

  let baseline_answer: string;
  let rag_answer: string;
  let cfg_answer: string;
  let caption: string;
  let similarity: number;
  let highlights: string[] = [];
  const uncertainty_score = isOpacity || isFracture ? 2.14 : 0.83;
  const gated = uncertainty_score >= MOCK_THRESHOLD;

  if (isOpacity) {
    baseline_answer = 'Yes, there is an opacity in the left lower lobe.';
    rag_answer = 'Yes, bilateral lower lobe opacity is present, consistent with pneumonia.';
    cfg_answer = 'Yes. The left lower lobe shows a homogeneous opacity with air bronchograms, most consistent with lobar pneumonia.';
    caption = 'Bilateral lower lobe consolidation with air bronchograms, consistent with lobar pneumonia.';
    similarity = 0.87;
    highlights = ['consolidation', 'air bronchograms'];
  } else if (isFracture) {
    baseline_answer = 'Yes, a fracture is visible at the cortex.';
    rag_answer = 'Yes, an acute cortical fracture line is present with periosteal reaction.';
    cfg_answer = 'Yes. There is a transverse fracture through the mid-diaphysis with no significant displacement, consistent with a stress fracture.';
    caption = 'Transverse mid-diaphyseal fracture with minimal displacement and periosteal new bone formation.';
    similarity = 0.81;
    highlights = ['mid-diaphyseal fracture', 'periosteal new bone'];
  } else if (isAbnormal) {
    baseline_answer = 'Yes, there are abnormal findings.';
    rag_answer = 'Yes, the image demonstrates findings that are outside normal limits.';
    cfg_answer = 'Yes. The image shows abnormal signal intensity in the region of interest, warranting further evaluation.';
    caption = 'Abnormal signal intensity with surrounding edema, findings consistent with acute pathology.';
    similarity = 0.74;
    highlights = ['abnormal signal intensity', 'edema'];
  } else {
    baseline_answer = 'No significant abnormality is detected.';
    rag_answer = 'No significant abnormality is detected.';
    cfg_answer = 'No significant abnormality is detected.';
    caption = '';
    similarity = 0;
  }

  const retrieved_evidence = gated && caption ? { caption, similarity } : null;

  return {
    mock: true,
    baseline_answer,
    uncertainty_score,
    threshold: MOCK_THRESHOLD,
    gated,
    retrieved_evidence,
    highlights: retrieved_evidence ? highlights : [],
    rag_answer: gated ? rag_answer : baseline_answer,
    cfg_answer: gated ? cfg_answer : baseline_answer,
  };
}

export async function POST(req: NextRequest) {
  const body = await req.json();
  const { image, question, dataset, answer_type } = body;
  if (!question || typeof question !== 'string') {
    return NextResponse.json({ error: 'question required' }, { status: 400 });
  }

  const backend = backendConfig();
  if (backend) {
    let upstream: Response;
    try {
      upstream = await fetch(`${backend.url}/infer`, {
        method: 'POST',
        headers: backendHeaders(backend.token),
        // dataset and answer_type are optional: JSON.stringify drops them when undefined and the backend takes its default
        body: JSON.stringify({ image: image ?? '', question, dataset, answer_type }),
        signal: AbortSignal.timeout(BACKEND_TIMEOUT_MS),
      });
    } catch (e) {
      const timedOut = e instanceof Error && e.name === 'TimeoutError';
      console.error('analysis server not reachable:', e);
      return NextResponse.json(
        { error: backendProblem(null, timedOut ? 'timeout' : 'unreachable') },
        { status: timedOut ? 504 : 502 },
      );
    }
    if (!upstream.ok) {
      const detail = await upstream.text();
      console.error(`analysis server answered ${upstream.status}:`, detail.slice(0, 500));
      return NextResponse.json({ error: backendProblem(upstream.status, detail) }, { status: upstream.status });
    }
    return NextResponse.json(await upstream.json());
  }

  // Fallback: mock response (no real model)
  await new Promise((r) => setTimeout(r, 800));
  return NextResponse.json(mockInfer(question));
}
