import { CSSProperties, ReactNode } from 'react';
import { Arrow, Chip, SMALL, ScanGlyph } from './FigureParts';
import { shownHighlights } from '../lib/highlights';
import { CasePath, gauge, markText } from '../lib/trace';
import { formatScore } from '../lib/uncertainty';

// Figure 3 of the design, filled with the last run: the case, initial inference, expert-guided inference, the output,
// and the path the answer took.

export interface CaseResult {
  baseline_answer: string;
  cfg_answer: string;
  uncertainty_score: number | null;
  threshold: number;
  gated: boolean;
  retrieved_evidence: { caption: string; similarity: number; source?: string } | null;
  highlights?: string[];
  cfg_applied?: boolean;
  note?: string;
}

interface Props {
  path: CasePath;
  result: CaseResult | null;
  image: string | null;          // data URL of the case image
  dataset: string;               // label, e.g. VQA-RAD
  question: string;
  reference: string | null;      // the dataset's answer for an example case
}

const KEPT_REASON = {
  certain: '예측 엔트로피가 기준보다 낮아 실행하지 않았습니다',
  'no-kb': '검색 지식베이스가 없어 실행하지 않았습니다',
  'no-score': '불확실성 점수를 계산하지 못해 실행하지 않았습니다',
};

function Column({ title, color, bg, dim, running, children }: {
  title: string; color: string; bg: string; dim?: boolean; running?: boolean; children: ReactNode;
}) {
  return (
    <div
      className={running ? 'is-running' : undefined}
      style={{ background: bg, borderRadius: 8, padding: '10px 12px', minWidth: 0, opacity: dim ? 0.55 : 1 }}
    >
      <div style={{ fontSize: 12, fontWeight: 700, color, borderBottom: `1.5px solid ${color}`, paddingBottom: 4, marginBottom: 8, opacity: 0.9 }}>
        {title}
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>{children}</div>
    </div>
  );
}

function Item({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <div style={{ fontSize: 11.5, fontWeight: 700, marginBottom: 2 }}>{label}</div>
      <div style={{ fontSize: 12, lineHeight: 1.5, overflowWrap: 'anywhere' }}>{children}</div>
    </div>
  );
}

const WAIT: CSSProperties = { color: 'var(--muted-light)' };

export default function CaseCard({ path, result, image, dataset, question, reference }: Props) {
  const done = path.state === 'revised' || path.state === 'kept';
  const revised = path.state === 'revised';
  const running = path.state === 'running';
  const r = done ? result : null;
  const evidence = revised ? r?.retrieved_evidence ?? null : null;
  const marks = evidence ? markText(evidence.caption, shownHighlights(r ?? {})) : null;

  return (
    <div>
      <div className="case-grid">
        {/* The case */}
        <div style={{ background: '#fbf8ee', border: '1px solid #ece3c6', borderRadius: 8, padding: 10, minWidth: 0 }}>
          {image ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={image} alt="이 케이스의 영상" style={{ width: '100%', height: 96, objectFit: 'cover', borderRadius: 5, background: '#000', display: 'block' }} />
          ) : (
            <div style={{ display: 'flex', justifyContent: 'center', padding: '14px 0' }}><ScanGlyph size={64} /></div>
          )}
          <div style={{ fontSize: 12, fontWeight: 700, marginTop: 8 }}>{dataset}</div>
          <div style={{ fontSize: 12, lineHeight: 1.45, overflowWrap: 'anywhere', color: question ? 'var(--fg)' : 'var(--muted-light)' }}>
            {question || '질문을 입력하세요'}
          </div>
        </div>

        <Column title="초기 추론" color="var(--fig-initial)" bg="var(--fig-initial-bg)" running={running}>
          <Item label="입력">{dataset} 영상과 질문</Item>
          <Item label="초기 답">
            {r ? <span style={{ color: 'var(--fig-initial)', fontWeight: 600 }}>{r.baseline_answer}</span>
              : <span style={WAIT}>MedVLM 이 먼저 답합니다</span>}
          </Item>
          <Item label="불확실성">
            {r ? <Uncertainty score={r.uncertainty_score} threshold={r.threshold} high={r.gated} />
              : <span style={WAIT}>예측 엔트로피가 높으면 전문가 유도로 보냅니다</span>}
          </Item>
        </Column>

        <Column title="전문가 유도 추론" color="var(--fig-guided)" bg="var(--fig-guided-bg)" dim={path.state === 'kept'}>
          {path.state === 'kept' ? (
            <span style={{ fontSize: 12, color: 'var(--muted)' }}>{KEPT_REASON[path.reason]}</span>
          ) : (
            <>
              <Item label="입력">
                {evidence ? (
                  <>
                    같은 영상 · 질문 + 검색한 참조
                    <span style={{ ...SMALL, display: 'block' }}>
                      유사도 {evidence.similarity.toFixed(3)}{evidence.source ? ` · ${evidence.source}` : ''}
                    </span>
                  </>
                ) : <span style={WAIT}>같은 영상 · 질문 + 지식베이스에서 검색한 참조</span>}
              </Item>
              <Item label="전문가 강조">
                {marks ? (
                  <>
                    <span style={{ fontStyle: 'italic' }}>
                      &ldquo;{marks.segments.map((s, i) => s.hit ? (
                        <mark key={i} style={{ background: 'var(--fig-expert-bg)', color: 'var(--fig-expert)', fontWeight: 600, padding: '0 2px', borderRadius: 2 }}>
                          {s.text}
                        </mark>
                      ) : <span key={i}>{s.text}</span>)}&rdquo;
                    </span>
                    {marks.missing.length > 0 && (
                      <span style={{ display: 'flex', flexWrap: 'wrap', gap: 3, marginTop: 4 }}>
                        {marks.missing.map((m) => <Chip key={m} tone="expert">{m}</Chip>)}
                      </span>
                    )}
                    {marks.segments.every((s) => !s.hit) && marks.missing.length === 0 && (
                      <span style={{ ...SMALL, display: 'block' }}>강조한 말 없음</span>
                    )}
                  </>
                ) : <span style={WAIT}>참조에서 질문과 관련된 말을 고릅니다</span>}
              </Item>
              <Item label="생성">
                {r && r.cfg_applied === false
                  ? <span style={{ color: 'var(--muted)' }}>{r.note || '강조한 말이 없어 guidance 없이 생성했습니다'}</span>
                  : <span style={evidence ? undefined : WAIT}>전체 문맥과 강조어를 줄인 문맥의 logit 을 결합(CFG)합니다</span>}
              </Item>
            </>
          )}
        </Column>

        <Column title="케이스 결과" color="#4b5563" bg="var(--fig-out-bg)">
          {r ? (
            <Item label={revised ? '전문가 유도 답 (수정됨)' : '초기 답 유지'}>
              <span style={{ fontSize: 13.5, fontWeight: 700, color: revised ? 'var(--fig-expert)' : 'var(--fg)' }}>
                {revised ? r.cfg_answer : r.baseline_answer}
              </span>
              <span style={{ ...SMALL, display: 'block', marginTop: 3 }}>
                {revised ? '강조한 근거를 반영한 답입니다.' : '불확실성이 기준보다 낮거나 유도를 실행하지 못해 초기 답을 그대로 냅니다.'}
              </span>
            </Item>
          ) : <span style={{ ...WAIT, fontSize: 12 }}>최종 답이 여기에 표시됩니다</span>}
          {r && reference && (
            <Item label="데이터셋 정답"><span style={{ fontWeight: 600 }}>{reference}</span></Item>
          )}
        </Column>
      </div>

      <PathBar path={path} />
    </div>
  );
}

function Uncertainty({ score, threshold, high }: { score: number | null; threshold: number; high: boolean }) {
  const pos = gauge(score, threshold);
  const tone = score === null ? 'var(--muted)' : high ? 'var(--fig-pe)' : 'var(--certain)';
  return (
    <>
      <span style={{ position: 'relative', display: 'block', height: 7, borderRadius: 4, background: '#fff', border: '1px solid #ecd9d6', margin: '4px 0 3px' }}>
        {pos.score !== null && <span style={{ display: 'block', width: `${pos.score}%`, height: '100%', borderRadius: 4, background: tone }} />}
        <span title="기준 τ" style={{ position: 'absolute', top: -3, bottom: -3, left: `${pos.threshold}%`, width: 2, background: 'var(--fg)' }} />
      </span>
      <span style={SMALL}>H {formatScore(score)} · 기준 τ {formatScore(threshold)}</span>
      <span style={{ display: 'block', fontWeight: 600, color: tone }}>
        {score === null ? '점수 없음 → 초기 답 반환' : high ? '높음 → 전문가 유도' : '낮음 → 초기 답 반환'}
      </span>
    </>
  );
}

function Box({ children, color, active }: { children: ReactNode; color: string; active: boolean }) {
  return (
    <div
      style={{
        border: `1.5px solid ${active ? color : 'var(--border)'}`,
        background: active ? '#fff' : 'var(--surface)',
        color: active ? 'var(--fg)' : 'var(--muted)',
        borderRadius: 6,
        padding: '7px 8px',
        fontSize: 12,
        fontWeight: 600,
        textAlign: 'center',
      }}
    >
      {children}
    </div>
  );
}

function Link({ label, color, active }: { label: string; color: string; active: boolean }) {
  const c = active ? color : 'var(--border)';
  return (
    <div className="flow-arrow">
      <span style={{ fontSize: 10.5, fontWeight: 600, color: active ? color : 'var(--muted-light)' }}>{label}</span>
      <Arrow color={c} width={46} />
    </div>
  );
}

function PathBar({ path }: { path: CasePath }) {
  const revised = path.state === 'revised';
  const kept = path.state === 'kept';
  const done = revised || kept;
  return (
    <div style={{ marginTop: 12, border: '1px solid var(--border-light)', borderRadius: 8, padding: '10px 12px 8px', background: '#fcfdfe' }}>
      <div className="case-flow">
        <Box color="var(--fig-initial)" active>MedVLM + 엔트로피 추정</Box>
        <Link label="High entropy" color="var(--fig-initial)" active={!done || revised} />
        <Box color="var(--fig-guided)" active={!done || revised}>참조 검색 · 전문가 검토 + CFG</Box>
        <Link label="Revised" color="var(--fig-guided)" active={!done || revised} />
        <Box color="#4b5563" active>최종 답</Box>
      </div>
      <div
        className="case-bypass"
        style={{
          height: 14,
          borderStyle: 'none solid solid',
          borderWidth: 1.5,
          borderColor: kept ? 'var(--fig-initial)' : 'var(--border)',
          borderRadius: '0 0 6px 6px',
          position: 'relative',
        }}
      >
        <span
          aria-hidden
          style={{ position: 'absolute', right: -5, top: -5, fontSize: 9, lineHeight: 1, color: kept ? 'var(--fig-initial)' : 'var(--border)' }}
        >
          ▲
        </span>
      </div>
      <div style={{ textAlign: 'center', fontSize: 11, marginTop: 3, color: kept ? 'var(--fig-initial)' : 'var(--muted)', fontWeight: kept ? 600 : 400 }}>
        Low entropy: 초기 답 반환
      </div>
      <div style={{ ...SMALL, textAlign: 'center', marginTop: 2 }}>
        {path.state === 'idle' && '분석하면 이 케이스가 지난 경로가 표시됩니다'}
        {path.state === 'running' && '분석 중…'}
        {revised && '이 케이스: 엔트로피가 높아 전문가 유도로 답을 수정했습니다'}
        {kept && '이 케이스: 초기 답을 그대로 반환했습니다'}
      </div>
    </div>
  );
}
