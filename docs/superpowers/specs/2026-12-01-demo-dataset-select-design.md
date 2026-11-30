# 데모에서 데이터셋(VQA-RAD / SLAKE) 선택 — 설계 (2026-12-01 승인)

## 목적
시연 중에 앱을 다시 띄우지 않고 VQA-RAD 와 SLAKE 를 오간다. 필요한 파일은 `AIMS_shared` 에서 읽는다.

## 방식
- 고른 방식: Gradio 화면에 데이터셋 선택. 기반 모델은 한 번 올리고, LoRA 어댑터 두 개를 올려 전환한다. 임계값도 함께 바뀐다.
- 제외: 실행할 때 환경변수로 선택(바꾸려면 재시작), 전환마다 모델 다시 올리기(대기 시간이 길다).

## 범위
- `demo/run.py`, `demo/pipeline.py` 주변: 데이터셋별 어댑터 · 임계값. 설정 검사는 모델 로드 전에 끝낸다.
- `demo/gradio_app.py`: 선택 버튼. 설정된 데이터셋만 보여 준다.
- `demo/serve.py` 와 `app/api/infer/route.ts`: `dataset` 은 선택 항목. 없으면 기본 데이터셋.
- `demo/check.py`: `--dataset` 옵션.
- `demo/AIMS_VQA_Demo.ipynb`, `demo/README.md`: 실제 Drive 경로와 맞춘다. 저장된 실행 출력은 건드리지 않는다.

## 환경변수
- `PHI35_ADAPTER_VQARAD`, `PHI35_ADAPTER_SLAKE`, `PHI35_ENTROPY_VQARAD`, `PHI35_ENTROPY_SLAKE`
- 기존 `PHI35_ADAPTER` / `PHI35_ENTROPY` / `ENTROPY_THRESHOLD` 는 VQA-RAD 하나만 쓰는 설정으로 계속 동작한다.

## 파일 위치 (`MyDrive/` 기준)
- 어댑터 `AIMS_shared/checkpoints/phi35/`, 엔트로피 `AIMS_shared/uncertainty/phi35-<데이터셋>-eq4-v1/`
- RAG · 특징 캐시 `AIMS_shared/rag_assets/peir-roco-trainqa-v2-v1/` (Colab 로컬로 복사해서 쓴다)
- PEIR 캡션 · 키워드 `ExpertCFG_replication/`, VQA-RAD 이미지 `vqa_rad/VQA_RAD Image Folder`
- KB `phi35cfg_demo_kb/` (없으면 한 번 만든다. 두 데이터셋이 함께 쓴다)

## 하지 않는 것
화면 디자인 변경, Next.js 화면의 선택 버튼, 팀 레포(`AIMS_basement`) 수정, Phi-3 지원.

## 확인
CPU 테스트(가짜 모델)로 선택 · 임계값 · 오류를 확인한다. GPU 메모리와 실제 어댑터 전환은 Colab L4 에서 확인해야 한다.
