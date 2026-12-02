'use client';

import { useEffect, useState } from 'react';
import ImageUpload from '../components/ImageUpload';
import ConfidenceBadge from '../components/ConfidenceBadge';
import ResultPanel from '../components/ResultPanel';
import EvidencePanel from '../components/EvidencePanel';
import ExamplePicker from '../components/ExamplePicker';
import BackendStatus from '../components/BackendStatus';
import HowItWorks from '../components/HowItWorks';
import { errorMessage, resultNote } from '../lib/messages';
import { EXAMPLES, blockedReason, hasKorean } from '../lib/input';
import { shownHighlights } from '../lib/highlights';
import { Example, referenceFor } from '../lib/examples';
import { createLatest } from '../lib/latest';

interface InferResult {
  baseline_answer: string;
  uncertainty_score: number | null;
  gated: boolean;
  retrieved_evidence: { caption: string; similarity: number; source?: string } | null;
  rag_answer: string;
  cfg_answer: string;
  threshold: number;
  note?: string;
  mock?: boolean;
  highlights?: string[];
  cfg_applied?: boolean;
  // What was sent for this result: the inputs may be edited afterwards.
  asked: { dataset: string; question: string; reference: Example | null };
}

function readAsDataUrl(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result as string);
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}

const DATASETS = [
  { value: 'vqarad', label: 'VQA-RAD' },
  { value: 'slake', label: 'SLAKE' },
] as const;

const MODES = [
  { value: 'baseline', label: 'Baseline', field: 'baseline_answer', help: '영상과 질문만으로 답합니다.' },
  { value: 'rag', label: 'w-RAG', field: 'rag_answer', help: '검색한 유사 사례의 설명을 함께 보고 답합니다.' },
  { value: 'cfg', label: 'Expert-CFG', field: 'cfg_answer', help: '유사 사례에서 중요한 말을 강조해 답합니다.' },
] as const;

type Dataset = (typeof DATASETS)[number]['value'];
type Mode = (typeof MODES)[number]['value'];

export default function Page() {
  const [image, setImage] = useState<string | null>(null);   // data URL
  const [question, setQuestion] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<InferResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [dataset, setDataset] = useState<Dataset>('vqarad');
  const [mode, setMode] = useState<Mode>('baseline');
  const [picked, setPicked] = useState<Example | null>(null);
  const [nextImage] = useState(createLatest);

  const imageB64 = image ? image.split(',')[1] : null;
  const blocked = blockedReason(imageB64 !== null, question);

  // A result belongs to the image it was made from.
  function changeImage(dataUrl: string | null) {
    setImage(dataUrl);
    setResult(null);
    setError(null);
  }

  function uploadImage(dataUrl: string | null) {
    nextImage();                        // an example still loading must not replace the upload
    setPicked(null);
    changeImage(dataUrl);
  }

  async function pickExample(example: Example) {
    const isLatest = nextImage();
    setPicked(example);
    setDataset(example.dataset);
    setQuestion(example.question);
    changeImage(null);
    try {
      const res = await fetch(`/examples/${example.image}`);
      if (!res.ok) throw new Error(String(res.status));
      const dataUrl = await readAsDataUrl(await res.blob());
      if (isLatest()) changeImage(dataUrl);
    } catch {
      if (isLatest()) setError('예시 영상을 불러오지 못했습니다');
    }
  }

  async function run() {
    if (loading || blocked) return;
    setLoading(true);
    setResult(null);
    setError(null);
    setMode('baseline');
    const reference = referenceFor(picked, question);
    try {
      const res = await fetch('/api/infer', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        // the example's own label decides closed / open; otherwise the backend guesses from the question
        body: JSON.stringify({ image: imageB64, question, dataset, answer_type: reference?.answer_type }),
      });
      if (!res.ok) throw new Error(errorMessage(await res.text(), res.status));
      setResult({ ...(await res.json()), asked: { dataset, question, reference } });
    } catch (e) {
      setError(e instanceof Error ? e.message : '오류 발생');
    } finally {
      setLoading(false);
    }
  }

  function onKeyDown(e: React.KeyboardEvent) {
    if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) run();
  }

  return (
    <div style={{ minHeight: '100vh', background: 'var(--bg)' }}>
      {/* Top accent bar */}
      <div style={{ height: 3, background: 'linear-gradient(90deg, #0369a1 0%, #0284c7 60%, #38bdf8 100%)' }} />

      {/* Header */}
      <header
        style={{
          background: 'var(--bg-card)',
          borderBottom: '1px solid var(--border)',
          boxShadow: 'var(--shadow-sm)',
        }}
      >
        <div
          style={{
            padding: '0 24px',
            height: 52,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            {/* Medical cross icon */}
            <svg width="22" height="22" viewBox="0 0 22 22" fill="none" aria-hidden>
              <rect x="8" y="2" width="6" height="18" rx="1.5" fill="#0369a1" />
              <rect x="2" y="8" width="18" height="6" rx="1.5" fill="#0369a1" />
            </svg>
            <div>
              <span style={{ fontSize: 15, fontWeight: 600, color: 'var(--accent)', letterSpacing: '-0.02em' }}>
                AIMS
              </span>
              <span style={{ fontSize: 15, fontWeight: 400, color: 'var(--fg)', marginLeft: 5, letterSpacing: '-0.02em' }}>
                VQA Demo
              </span>
            </div>
            <span
              className="hdr-secondary"
              style={{
                fontSize: 11,
                color: 'var(--muted)',
                borderLeft: '1px solid var(--border)',
                paddingLeft: 12,
                marginLeft: 4,
              }}
            >
              Medical Visual Question Answering
            </span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <BackendStatus />
            <span
              className="hdr-secondary"
              style={{
                fontSize: 11,
                color: 'var(--muted-light)',
                background: 'var(--surface)',
                border: '1px solid var(--border-light)',
                borderRadius: 4,
                padding: '2px 8px',
              }}
            >
              Phi-3.5V · BiomedCLIP
            </span>
          </div>
        </div>
      </header>

      {/* Main */}
      <main style={{ padding: '24px 24px' }}>

        <HowItWorks
          loading={loading}
          result={result}
          image={image}
          dataset={DATASETS.find((d) => d.value === (result?.asked.dataset ?? dataset))?.label ?? ''}
          question={result ? result.asked.question : question}
          reference={result?.asked.reference?.answer ?? null}
        />

        {/* Input card */}
        <div
          style={{
            background: 'var(--bg-card)',
            border: '1px solid var(--border)',
            borderRadius: 8,
            boxShadow: 'var(--shadow-sm)',
            padding: '20px 24px',
            marginBottom: 20,
          }}
        >
          <div style={{ marginBottom: 14, display: 'flex', alignItems: 'center', gap: 8 }}>
            <span
              style={{
                fontSize: 11,
                fontWeight: 600,
                textTransform: 'uppercase',
                letterSpacing: '0.08em',
                color: 'var(--accent)',
              }}
            >
              Case Input
            </span>
            <div style={{ flex: 1, height: 1, background: 'var(--border-light)' }} />
          </div>

          <p style={{ margin: '0 0 4px', fontSize: 13, color: 'var(--muted)' }}>
            영상을 올리거나 예시 영상을 고르고, 영어로 질문하세요.
          </p>
          <p style={{ margin: '0 0 12px', fontSize: 11.5, color: 'var(--muted-light)' }}>
            연구용 데모이며 진단에 쓰지 않습니다. 환자를 식별할 수 있는 영상은 올리지 마세요.
          </p>

          <div className="case-input">
            <ImageUpload preview={image} onImage={uploadImage} disabled={loading} />

            <div style={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', gap: 10 }}>
              <div role="group" aria-label="데이터셋" style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 6 }}>
                <span style={{ fontSize: 12, fontWeight: 500, color: 'var(--muted)', marginRight: 4 }}>
                  Dataset
                </span>
                {DATASETS.map((d) => (
                  <button
                    key={d.value}
                    type="button"
                    onClick={() => setDataset(d.value)}
                    aria-pressed={dataset === d.value}
                    disabled={loading}
                    style={{
                      padding: '4px 14px',
                      borderRadius: 5,
                      border: `1px solid ${dataset === d.value ? 'var(--accent)' : 'var(--border)'}`,
                      background: dataset === d.value ? 'var(--accent)' : 'var(--bg-card)',
                      color: dataset === d.value ? '#ffffff' : 'var(--muted)',
                      cursor: loading ? 'default' : 'pointer',
                      fontFamily: 'inherit',
                      fontSize: 12,
                      fontWeight: 500,
                    }}
                  >
                    {d.label}
                  </button>
                ))}
              </div>
              <ExamplePicker
                dataset={dataset}
                selectedId={picked && image ? picked.id : null}
                onPick={pickExample}
                disabled={loading}
              />
              <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 6 }}>
                <span style={{ fontSize: 12, fontWeight: 500, color: 'var(--muted)', marginRight: 4 }}>
                  예시 질문
                </span>
                {EXAMPLES[dataset].map((example) => (
                  <button
                    key={example}
                    type="button"
                    onClick={() => setQuestion(example)}
                    disabled={loading}
                    style={{
                      padding: '3px 10px',
                      borderRadius: 20,
                      border: '1px solid var(--border)',
                      background: 'var(--surface)',
                      color: 'var(--accent)',
                      cursor: loading ? 'default' : 'pointer',
                      fontFamily: 'inherit',
                      fontSize: 12,
                      textAlign: 'left',
                    }}
                  >
                    {example}
                  </button>
                ))}
              </div>
              <label htmlFor="question" style={{ fontSize: 12, fontWeight: 500, color: 'var(--muted)' }}>
                Clinical Question
              </label>
              <textarea
                id="question"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                onKeyDown={onKeyDown}
                placeholder="e.g. Is there opacity in the left lower lobe?"
                style={{
                  width: '100%',
                  height: 110,
                  padding: '10px 12px',
                  border: '1px solid var(--border)',
                  borderRadius: 6,
                  resize: 'vertical',
                  fontFamily: 'inherit',
                  fontSize: 14,
                  lineHeight: 1.6,
                  outline: 'none',
                  background: 'var(--bg-card)',
                  color: 'var(--fg)',
                  transition: 'border-color 0.15s',
                }}
                onFocus={(e) => { e.target.style.borderColor = 'var(--accent-mid)'; }}
                onBlur={(e) => { e.target.style.borderColor = 'var(--border)'; }}
              />
              {hasKorean(question) && (
                <div style={{ fontSize: 12, color: 'var(--uncertain)' }}>
                  모델은 영어 질문으로 학습했습니다. 영어로 써 주세요.
                </div>
              )}
              <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 }}>
                <button
                  onClick={run}
                  disabled={loading || blocked !== null}
                  style={{
                    padding: '7px 20px',
                    borderRadius: 5,
                    border: 'none',
                    background: loading || blocked ? 'var(--border)' : 'var(--accent)',
                    color: loading || blocked ? 'var(--muted)' : '#ffffff',
                    cursor: loading || blocked ? 'default' : 'pointer',
                    fontFamily: 'inherit',
                    fontSize: 13,
                    fontWeight: 500,
                    letterSpacing: '0.01em',
                    transition: 'background 0.15s',
                  }}
                >
                  {loading ? (
                    <span style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
                      <Spinner />
                      분석 중...
                    </span>
                  ) : (
                    '분석 실행'
                  )}
                </button>
                {loading ? (
                  <Elapsed />
                ) : (
                  <span style={{ fontSize: 12, color: blocked ? 'var(--muted)' : 'var(--muted-light)' }}>
                    {blocked ?? 'Ctrl / ⌘ + Enter'}
                  </span>
                )}
                {error && (
                  <span
                    style={{
                      fontSize: 12,
                      color: '#b91c1c',
                      background: '#fef2f2',
                      border: '1px solid #fecaca',
                      borderRadius: 4,
                      padding: '2px 10px',
                    }}
                  >
                    {error}
                  </span>
                )}
              </div>
            </div>
          </div>
        </div>

        {/* Results */}
        {result && (
          <div
            style={{
              background: 'var(--bg-card)',
              border: '1px solid var(--border)',
              borderRadius: 8,
              boxShadow: 'var(--shadow-sm)',
            }}
          >
            <div
              style={{
                padding: '12px 24px',
                borderBottom: '1px solid var(--border-light)',
                display: 'flex',
                alignItems: 'center',
                gap: 8,
              }}
            >
              <span
                style={{
                  fontSize: 11,
                  fontWeight: 600,
                  textTransform: 'uppercase',
                  letterSpacing: '0.08em',
                  color: 'var(--accent)',
                }}
              >
                Analysis Results
              </span>
              {result.mock && (
                <span
                  style={{
                    fontSize: 11,
                    color: 'var(--muted)',
                    background: 'var(--surface)',
                    border: '1px solid var(--border)',
                    borderRadius: 4,
                    padding: '1px 8px',
                    whiteSpace: 'nowrap',
                  }}
                >
                  예시 답
                </span>
              )}
              <div style={{ flex: 1, height: 1, background: 'var(--border-light)' }} />
              {result.asked.reference && (
                <span
                  title="데이터셋에 기록된 정답입니다. 모델 답과 비교해 보세요."
                  style={{
                    fontSize: 12,
                    color: 'var(--fg)',
                    background: 'var(--surface)',
                    border: '1px solid var(--border)',
                    borderRadius: 20,
                    padding: '3px 10px',
                    overflowWrap: 'anywhere',
                  }}
                >
                  <span style={{ color: 'var(--muted)' }}>데이터셋 정답 </span>
                  <b>{result.asked.reference.answer}</b>
                </span>
              )}
              <ConfidenceBadge
                score={result.uncertainty_score}
                threshold={result.threshold}
                gated={result.gated}
              />
            </div>

            <div style={{ padding: '14px 16px' }}>
              <div
                role="radiogroup"
                aria-label="답변 모드"
                style={{ display: 'flex', flexWrap: 'wrap', gap: '8px 28px', marginBottom: 12 }}
              >
                {MODES.map((m) => (
                  <label
                    key={m.value}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: 6,
                      fontSize: 13,
                      fontWeight: mode === m.value ? 600 : 400,
                      cursor: 'pointer',
                    }}
                  >
                    <input
                      type="radio"
                      name="mode"
                      value={m.value}
                      checked={mode === m.value}
                      onChange={() => setMode(m.value)}
                      style={{ accentColor: 'var(--accent)' }}
                    />
                    {m.label}
                  </label>
                ))}
              </div>

              <div style={{ fontSize: 12, color: 'var(--muted)', marginBottom: 10 }}>
                {MODES.find((m) => m.value === mode)?.help}
              </div>

              {MODES.map((m) => (
                <ResultPanel
                  key={m.value}
                  answer={result[m.field]}
                  dataset={result.asked.dataset}
                  question={result.asked.question}
                  method={m.value}
                  note={resultNote(result, m.value)}
                  hidden={mode !== m.value}
                />
              ))}
            </div>
            {mode !== 'baseline' && result.gated && (
              <EvidencePanel
                evidence={result.retrieved_evidence}
                highlights={mode === 'cfg' ? shownHighlights(result) : undefined}
              />
            )}
          </div>
        )}

        {/* Empty state */}
        {!result && !loading && (
          <div
            style={{
              background: 'var(--bg-card)',
              border: '1px dashed var(--border)',
              borderRadius: 8,
              padding: '44px 20px',
              textAlign: 'center',
              color: 'var(--muted)',
            }}
          >
            <svg width="36" height="36" viewBox="0 0 36 36" fill="none" style={{ margin: '0 auto 12px', display: 'block', opacity: 0.35 }} aria-hidden>
              <rect x="4" y="4" width="28" height="28" rx="4" stroke="#0369a1" strokeWidth="1.5" />
              <circle cx="18" cy="16" r="5" stroke="#0369a1" strokeWidth="1.5" />
              <path d="M11 28c0-3.866 3.134-7 7-7s7 3.134 7 7" stroke="#0369a1" strokeWidth="1.5" strokeLinecap="round" />
            </svg>
            <div style={{ fontSize: 14, fontWeight: 500, marginBottom: 4 }}>분석 결과가 여기에 표시됩니다</div>
            <div style={{ fontSize: 12, color: 'var(--muted-light)' }}>
              Baseline · w-RAG · Expert-CFG 세 가지 방법을 비교합니다
            </div>
          </div>
        )}

        {/* Footer */}
        <div
          style={{
            marginTop: 20,
            display: 'flex',
            justifyContent: 'space-between',
            fontSize: 11,
            color: 'var(--muted-light)',
          }}
        >
          <span>AIMS Lab · Medical VQA Research</span>
          <span>Baseline / Retrieval-Augmented Generation / Classifier-Free Guidance</span>
        </div>
      </main>
    </div>
  );
}

// Seconds since the request was sent; mounted only while it runs.
function Elapsed() {
  const [seconds, setSeconds] = useState(0);

  useEffect(() => {
    const started = Date.now();
    const timer = setInterval(() => setSeconds(Math.floor((Date.now() - started) / 1000)), 500);
    return () => clearInterval(timer);
  }, []);

  return (
    <span style={{ fontSize: 12, color: 'var(--muted)' }}>
      {seconds}초 경과 · 모델 첫 실행은 몇 분 걸릴 수 있습니다
    </span>
  );
}

function Spinner() {
  return (
    <svg
      width="13"
      height="13"
      viewBox="0 0 13 13"
      fill="none"
      style={{ animation: 'spin 0.8s linear infinite' }}
      aria-hidden
    >
      <style>{`@keyframes spin{to{transform:rotate(360deg)}}`}</style>
      <circle cx="6.5" cy="6.5" r="5" stroke="currentColor" strokeWidth="1.5" strokeOpacity="0.3" />
      <path d="M6.5 1.5a5 5 0 0 1 5 5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
    </svg>
  );
}
