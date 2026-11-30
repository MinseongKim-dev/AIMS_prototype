# 웹 결과 화면 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 웹 화면에서 답변 모드를 골라 보고, 불확실성 점수 · 기준 · 의미를 확인하며, 데이터셋을 고른다.

**Architecture:** 표시 규칙은 순수 함수 `lib/uncertainty.ts` 에 모으고, 화면은 기존 컴포넌트를 고친다. 서버는 목업 응답에 `threshold` 를 더하는 것만 바꾼다.

**Tech Stack:** Next.js 16.2.10, React 19.2.4, `node --test` (Node 24)

**Spec:** `docs/superpowers/specs/2026-12-01-web-result-modes-design.md`

## Global Constraints

- 문구와 표시 형식은 Spec 의 것을 그대로 쓴다.
- 새 npm 패키지를 넣지 않는다. 스타일은 기존처럼 인라인 + CSS 변수.
- `app/` 을 고치기 전에 `node_modules/next/dist/docs/` 의 해당 안내를 읽는다.
- Python 백엔드, Gradio, 노트북은 건드리지 않는다. 커밋 · 푸시는 요청받을 때만.

## Review Focus

1. 백엔드가 `uncertainty_score: null` 을 줌 → `점수 없음`, 화면이 깨지지 않는다. (Task 1)
2. 점수가 1.5 미만인데 `gated: true` → 배지는 `불확실`. (Task 1)
3. 새 분석 → 모드는 Baseline, +1/−1 은 초기화, 설명 창은 닫힘. (Task 2)
4. 설명 창은 Esc 와 바깥 클릭으로 닫히고, 좁은 화면에서 잘리지 않는다. (Task 2)
5. 긴 답변 · 휴대폰 폭에서 라디오 버튼과 답 칸이 가로로 넘치지 않는다. (Task 2)

---

### Task 1: 점수 표시 규칙

**Files:**
- Create: `lib/uncertainty.ts`, `lib/uncertainty.test.mjs`
- Modify: `app/api/infer/route.ts`, `package.json` (`"test": "node --test lib/"` 가 안 되면 파일 경로를 직접 적는다)

**Interfaces:**
- Produces: `formatScore(v: number | null): string`, `badgeText(score: number | null, threshold: number, gated: boolean): string`; `/api/infer` 목업 응답에 `threshold: 1.5`, `mock: true`

- [ ] **Step 1: 실패하는 테스트**

```js
test('score formats', () => {
  assert.equal(formatScore(2.14), '2.14');
  assert.equal(formatScore(0.0004), '< 0.01');
  assert.equal(formatScore(0), '0.00');
  assert.equal(formatScore(null), '점수 없음');
});
test('badge follows gated, not a fixed 1.5', () => {
  assert.equal(badgeText(1.2, 1.0, true), '불확실 1.20 / 기준 1.00');
  assert.equal(badgeText(0.83, 1.5, false), '확실 0.83 / 기준 1.50');
  assert.equal(badgeText(null, 1.5, false), '점수 없음');
});
```

- [ ] **Step 2:** `node --test lib/uncertainty.test.mjs` → 모듈이 없어 실패
- [ ] **Step 3:** 두 함수 구현, 목업에 `threshold` · `mock` 추가 (`gated` 도 같은 상수로 계산)
- [ ] **Step 4:** 같은 명령 → 2 pass

---

### Task 2: 화면

**Files:**
- Modify: `app/page.tsx`, `components/ConfidenceBadge.tsx`, `components/ResultPanel.tsx`, `components/EvidencePanel.tsx`

**Interfaces:**
- Consumes: Task 1 의 함수와 응답 필드
- Produces: `ConfidenceBadge({ score, threshold, gated })` (버튼 + 설명 창), `ResultPanel({ label, answer, question, method, note?, hidden })`

- [ ] **Step 1:** `ConfidenceBadge`: 배지 자체가 `ⓘ` 가 붙은 버튼(`aria-expanded`). 누르면 설명 창. 헤더의 중복 배지는 지우고 결과 카드에만 둔다.
- [ ] **Step 2:** `page.tsx`: `dataset` 상태(`vqarad` 기본)와 버튼 두 개, 요청 본문에 포함. `mode` 라디오(`name="mode"`)와 새 분석 시 `baseline` 초기화. 세 `ResultPanel` 은 모두 마운트하고 고른 것만 보인다(평가 상태 유지). 결과마다 증가하는 key 로 평가 · 설명 창을 초기화. `mock` 이면 `예시 답` 표시.
- [ ] **Step 3:** `EvidencePanel` 은 `mode !== 'baseline'` 일 때만 렌더. 안 걸린 경우의 문구는 `확신이 충분해 검색을 쓰지 않았습니다`, 걸렸는데 근거가 없으면 `검색 결과 없음`.
- [ ] **Step 4: 검증** — `npm run lint`, `npm run build`, `node --test lib/uncertainty.test.mjs` 성공. 개발 서버를 Playwright 로 열어 Review Focus 3~5 와 모드 전환, 데이터셋 값이 요청에 실리는지 확인하고 데스크톱 · 390px 화면을 캡처해 본다.
