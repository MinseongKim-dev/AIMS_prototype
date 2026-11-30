'use client';

import { useState } from 'react';
import ImageUpload from '../components/ImageUpload';
import ConfidenceBadge from '../components/ConfidenceBadge';
import ResultPanel from '../components/ResultPanel';
import EvidencePanel from '../components/EvidencePanel';

interface InferResult {
  baseline_answer: string;
  uncertainty_score: number;
  gated: boolean;
  retrieved_evidence: { caption: string; similarity: number } | null;
  rag_answer: string;
  cfg_answer: string;
}

export default function Page() {
  const [imageB64, setImageB64] = useState<string | null>(null);
  const [question, setQuestion] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<InferResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function run() {
    if (!question.trim()) return;
    setLoading(true);
    setResult(null);
    setError(null);
    try {
      const res = await fetch('/api/infer', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ image: imageB64 ?? '', question }),
      });
      if (!res.ok) throw new Error(await res.text());
      setResult(await res.json());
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
    <div style={{ maxWidth: 1100, margin: '0 auto', padding: '20px 16px' }}>
      {/* Header */}
      <div
        style={{
          display: 'flex',
          alignItems: 'baseline',
          justifyContent: 'space-between',
          borderBottom: '1px solid var(--border)',
          paddingBottom: 10,
          marginBottom: 20,
        }}
      >
        <span style={{ fontSize: 15, fontWeight: 500, letterSpacing: '-0.01em' }}>
          AIMS VQA Demo
        </span>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          {result && <ConfidenceBadge score={result.uncertainty_score} />}
          <span style={{ fontSize: 11, color: 'var(--muted)' }}>
            Phi-3.5V · RAG · Expert-CFG
          </span>
        </div>
      </div>

      {/* Input area */}
      <div style={{ display: 'flex', gap: 16, alignItems: 'flex-start', marginBottom: 20 }}>
        <ImageUpload onImage={(b64) => setImageB64(b64)} />

        <div style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: 8 }}>
          <textarea
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={onKeyDown}
            placeholder="질문을 영어로 입력하세요. (예: Is there opacity in the left lower lobe?)"
            style={{
              width: '100%',
              height: 120,
              padding: '8px 10px',
              border: '1px solid var(--border)',
              resize: 'vertical',
              fontFamily: 'inherit',
              fontSize: 14,
              lineHeight: 1.5,
              outline: 'none',
              background: 'var(--bg)',
              color: 'var(--fg)',
            }}
          />
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <button
              onClick={run}
              disabled={loading || !question.trim()}
              style={{
                padding: '5px 16px',
                border: '1px solid var(--fg)',
                background: loading || !question.trim() ? 'var(--surface)' : 'var(--fg)',
                color: loading || !question.trim() ? 'var(--muted)' : 'var(--bg)',
                cursor: loading || !question.trim() ? 'default' : 'pointer',
                fontFamily: 'inherit',
                fontSize: 13,
              }}
            >
              {loading ? '분석 중...' : '분석'}
            </button>
            <span style={{ fontSize: 11, color: 'var(--muted)' }}>⌘+Enter</span>
          </div>
          {error && (
            <span style={{ fontSize: 13, color: '#c00' }}>{error}</span>
          )}
        </div>
      </div>

      {/* Results */}
      {result && (
        <div style={{ border: '1px solid var(--border)' }}>
          <div style={{ display: 'flex' }}>
            <ResultPanel
              label="Baseline"
              answer={result.baseline_answer}
              question={question}
              method="baseline"
            />
            <ResultPanel
              label="w-RAG"
              answer={result.rag_answer}
              question={question}
              method="rag"
              highlighted={result.gated}
            />
            <ResultPanel
              label="Expert-CFG"
              answer={result.cfg_answer}
              question={question}
              method="cfg"
              highlighted={result.gated}
            />
          </div>
          <EvidencePanel evidence={result.retrieved_evidence} gated={result.gated} />
        </div>
      )}

      {/* Empty state */}
      {!result && !loading && (
        <div
          style={{
            border: '1px solid var(--border-light)',
            padding: '30px 14px',
            textAlign: 'center',
            color: 'var(--muted)',
            fontSize: 13,
          }}
        >
          이미지를 올리고 질문을 입력한 뒤 분석 버튼을 누르세요.
        </div>
      )}
    </div>
  );
}
