# AIMS VQA Demo

의사가 의료 영상 질의(VQA)를 입력하면 Baseline / w-RAG / Expert-CFG 세 가지 답변과 근거(검색된 유사 캡션)·신뢰도(엔트로피 기반)를 비교하는 데모.

## 로컬 실행

```bash
npm install
npm run dev
```

## 배포

Vercel 연결됨. `claude/epic-clarke-75vlav` 브랜치 푸시 시 자동 프리뷰 배포.

## 백엔드 연결

현재 `/api/infer`는 목업 응답을 반환한다. 실제 Phi-3.5V 모델이 준비되면 `app/api/infer/route.ts`의 `mockInfer` 함수를 실제 엔드포인트 호출로 교체한다.

## 피드백 로그

`+1 / −1` 버튼 클릭 시 `logs/feedback.jsonl`에 기록된다 (`.gitignore`에 포함됨).
