import { ReactNode } from 'react';
import { Arrow, Chip, Chips, DownArrow, LABEL, SMALL, ScanGlyph } from './FigureParts';

// Figure 2 of the design: the flow on one row, then zoom panels for predictive entropy and expert guidance. Fixed content.

function Node({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div style={{ minWidth: 0, textAlign: 'center' }}>
      <div style={{ ...LABEL, marginBottom: 8 }}>{title}</div>
      <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 5 }}>{children}</div>
    </div>
  );
}

function FlowArrow({ label, color }: { label?: string; color?: string }) {
  return (
    <div className="flow-arrow">
      {label && <span style={{ fontSize: 10.5, fontWeight: 600, color, marginBottom: 2 }}>{label}</span>}
      <Arrow color={color} width={label ? 52 : 28} />
    </div>
  );
}

// Four bars per token: one next-token distribution, schematic.
function Bars({ heights }: { heights: number[] }) {
  return (
    <svg width="30" height="22" viewBox="0 0 30 22" aria-hidden style={{ display: 'block', margin: '0 auto' }}>
      {heights.map((h, i) => (
        <rect key={i} x={i * 7.5 + 1} y={22 - h} width="5.5" height={h} fill="var(--fig-pe)" opacity={h === Math.max(...heights) ? 1 : 0.35} />
      ))}
    </svg>
  );
}

const TOKENS: [string, number[]][] = [
  ['The', [6, 21, 9, 4]],
  ['image', [19, 8, 5, 3]],
  ['shows', [8, 11, 17, 21]],
  ['…', [7, 20, 12, 5]],
];

function Panel({ title, color, bg, children }: { title: string; color: string; bg: string; children: ReactNode }) {
  return (
    <div style={{ border: `1.5px solid ${color}`, borderRadius: 10, background: bg, padding: '12px 14px', minWidth: 0 }}>
      <div style={{ ...LABEL, textAlign: 'center', marginBottom: 10 }}>{title}</div>
      {children}
    </div>
  );
}

export default function MethodDiagram() {
  return (
    <figure style={{ margin: 0 }}>
      <div className="method-flow">
        <Node title="영상과 질문">
          <ScanGlyph />
          <span style={SMALL}>What does this image show?</span>
        </Node>
        <FlowArrow />
        <Node title="초기 MedVLM 답">
          <Chips items={[['The'], ['image'], ['shows'], ['…']]} />
          <span style={{ fontSize: 12.5, fontWeight: 600, color: 'var(--fig-initial)' }}>초기 답</span>
        </Node>
        <FlowArrow />
        <Node title="예측 엔트로피">
          <span style={{ fontSize: 20, fontWeight: 700, color: 'var(--fig-pe)', letterSpacing: '0.02em' }}>PE</span>
          <span style={{ ...SMALL, display: 'flex', alignItems: 'center', gap: 4 }}>
            <span aria-hidden>↳</span> Low: 초기 답 유지
          </span>
        </Node>
        <FlowArrow label="High" color="var(--fig-expert)" />
        <Node title="전문가 유도 생성">
          <Chips items={[['…'], ['c₁', 'expert'], ['c₂', 'expert'], ['…']]} />
        </Node>
        <FlowArrow color="var(--fig-expert)" />
        <Node title="전문가 유도 답">
          <span style={{ fontSize: 13.5, fontWeight: 700, color: 'var(--fig-expert)' }}>수정된 답</span>
          <span style={SMALL}>강조한 근거를 반영</span>
        </Node>
      </div>

      <svg className="zoom-bands" viewBox="0 0 100 10" preserveAspectRatio="none" aria-hidden>
        <polygon points="39.7,0 53.4,0 49,10 0,10" fill="var(--fig-pe)" opacity="0.13" />
        <polygon points="61.6,0 79.5,0 100,10 51,10" fill="var(--fig-expert)" opacity="0.13" />
      </svg>

      <div className="method-panels">
        <Panel title="토큰 확률로 답의 불확실성 추정" color="#e6b27a" bg="var(--fig-pe-bg)">
          <div className="pe-grid">
            {TOKENS.map(([token, heights], i) => (
              <div key={token} style={{ textAlign: 'center' }}>
                <Chip>{token}</Chip>
                <DownArrow color="var(--fig-pe)" />
                <Bars heights={heights} />
                <div style={{ fontSize: 11.5, fontWeight: 700, color: 'var(--fig-pe)', marginTop: 2 }}>
                  H<sub>{i + 1}</sub>
                </div>
              </div>
            ))}
            <div style={{ display: 'flex', alignItems: 'center', gap: 4, paddingBottom: 1 }}>
              <Arrow color="var(--fig-pe)" width={20} />
              <span
                style={{
                  border: '1px solid #e6b27a', background: '#fff', borderRadius: 5, padding: '4px 8px',
                  fontSize: 11.5, fontWeight: 600, whiteSpace: 'nowrap',
                }}
              >
                평균 엔트로피
              </span>
            </div>
          </div>
          <div style={{ ...SMALL, marginTop: 10, textAlign: 'center' }}>
            토큰마다 다음 토큰 분포의 엔트로피 H<sub>i</sub> 를 구해 평균합니다.
            평균이 기준 τ(평가 세트 상위 5% 경계) 이상이면 전문가 유도로 보냅니다.
          </div>
          <div style={{ fontSize: 10, color: 'var(--muted-light)', marginTop: 4, textAlign: 'center' }}>막대는 개념도입니다</div>
        </Panel>

        <Panel title="참조 검색과 전문가 검토" color="#8fcbb0" bg="var(--fig-expert-bg)">
          <div style={{ textAlign: 'center' }}>
            <span style={{ ...SMALL, marginRight: 6 }}>주석 달린 참조</span>
            <Chips items={[['…'], ['c₁', 'expert'], ['c₂', 'expert'], ['…']]} />
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8, marginTop: 4, textAlign: 'center' }}>
            <div>
              <DownArrow color="var(--fig-expert)" />
              <div style={{ fontSize: 11.5, fontWeight: 600, marginBottom: 3 }}>전체 문맥</div>
              <Chips items={[['…'], ['c₁', 'expert'], ['c₂', 'expert'], ['…']]} />
            </div>
            <div>
              <DownArrow color="var(--fig-expert)" />
              <div style={{ fontSize: 11.5, fontWeight: 600, marginBottom: 3 }}>강조어 임베딩 축소</div>
              <Chips items={[['…'], ['αc₁', 'scaled'], ['αc₂', 'scaled'], ['…']]} />
            </div>
          </div>
          <DownArrow color="var(--fig-model)" />
          <div
            style={{
              background: 'var(--fig-model-bg)', border: '1px solid #b7bdf3', borderRadius: 6, padding: '5px 8px',
              fontSize: 11.5, fontWeight: 600, textAlign: 'center',
            }}
          >
            공유 MedVLM (Phi-3.5V) — 두 문맥으로 각각 logit 계산
          </div>
          <DownArrow color="var(--fig-expert)" />
          <div style={{ textAlign: 'center' }}>
            <span
              style={{
                display: 'inline-block', background: '#fff', border: '1.5px solid var(--fig-expert)', borderRadius: 6,
                padding: '4px 10px', fontSize: 11.5, fontWeight: 600, color: 'var(--fig-expert)',
              }}
            >
              두 logit 결합(CFG) → 다음 토큰 예측
            </span>
          </div>
        </Panel>
      </div>

      <figcaption style={{ ...SMALL, marginTop: 10 }}>
        이 데모에서 참조는 BiomedCLIP 으로 지식베이스(PEIR · ROCO · train QA)에서 검색하고, 강조어는 질문과 겹치는 말이나 미리 뽑아 둔
        키워드로 자동으로 고릅니다 (사람 전문가의 주석이 아닙니다).
        <span style={{ color: 'var(--muted-light)' }}>
          {' '}구성 참고: Liang et al., <i>Uncertainty-Driven Expert Control</i>, ICCV 2025
        </span>
      </figcaption>
    </figure>
  );
}
