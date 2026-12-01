# 웹 사용성 개선 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** 처음 쓰는 사람이 설명 없이 영상을 올리고, 묻고, 답을 이해한다.

**Architecture:** 입력 규칙과 고정 문구는 `lib/input.ts`, 화면은 기존 컴포넌트를 고친다.

**Tech Stack:** Next.js 16.2.10, React 19.2.4, `node --test`

**Spec:** `docs/superpowers/specs/2026-12-01-web-usability-design.md`

## Global Constraints
- 새 npm 패키지 없음. 스타일은 인라인 + CSS 변수. Python 백엔드 · Gradio · 노트북은 건드리지 않는다.
- 영상 한도 3MB (`3 * 1024 * 1024` 바이트 초과는 거절). 영상을 자동으로 줄이지 않는다.
- 커밋 · 푸시는 요청받을 때만.

## Review Focus
1. 나쁜 파일을 올림 → 알리고, 이미 올린 영상은 유지.
2. 삭제 뒤 같은 파일을 다시 고름 → 다시 올라간다.
3. 결과가 있는 상태에서 영상을 바꾸거나 지움 → 옛 결과를 지운다. 분석 중에는 영상을 바꿀 수 없다.
4. Ctrl+Enter 도 버튼과 같은 조건을 지킨다.
5. 백엔드가 `highlights` 를 안 주거나 빈 목록 → `강조한 말 없음`.

### Task 1: 입력 규칙
**Files:** Create `lib/input.ts`, `lib/input.test.mjs`; Modify `package.json`, `app/api/infer/route.ts`
**Produces:** `MAX_IMAGE_BYTES`, `fileProblem(type: string, size: number): string | null`, `blockedReason(hasImage: boolean, question: string): string | null`, `hasKorean(text: string): boolean`, `EXAMPLES: Record<'vqarad' | 'slake', string[]>` (각 3개); 목업 응답 `highlights: string[]`
- [ ] 실패하는 테스트: 영상 아닌 형식 / 한도 초과 / 한도와 같은 크기 허용, 영상 없음 → `영상을 먼저 올리세요`, 질문 없음 → `질문을 입력하세요`, 둘 다 있으면 null, 한글 감지(자모 포함), 예시는 데이터셋별 영어 3개
- [ ] `node --test lib/input.test.mjs` 실패 확인 → 구현 → `npm test` 통과

### Task 2: 화면
**Files:** Modify `components/ImageUpload.tsx`, `components/ResultPanel.tsx`, `components/EvidencePanel.tsx`, `app/page.tsx`
**Interfaces:** `ImageUpload({ onImage(base64: string | null), disabled })`; `EvidencePanel({ evidence, highlights? })` (`highlights` 를 주면 강조한 말 칸을 보인다)
- [ ] 영상: 거절 이유 표시, 크게 보기(Esc · 바깥 클릭), 교체, 삭제
- [ ] 입력: 안내 문구, 예시 버튼, 꺼진 이유, 한글 경고, 경과 시간
- [ ] 결과: 모드 설명, Expert-CFG 의 강조한 말
- [ ] `npm test`, lint, build, 브라우저에서 Review Focus 1~5 와 390px 가로 넘침 확인
