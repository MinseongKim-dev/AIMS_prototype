# 데모 데이터셋 선택 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 앱을 다시 띄우지 않고 Gradio 화면에서 VQA-RAD / SLAKE 를 골라 추론한다.

**Architecture:** 데이터셋 설정(어댑터 · 임계값)은 모델 없는 새 모듈 `demo/datasets.py` 가 환경변수에서 읽는다. `Engine` 은 기반 모델을 한 번 올리고 LoRA 어댑터를 데이터셋 수만큼 올려, 요청마다 lock 안에서 전환한다.

**Tech Stack:** Python, peft (`load_adapter` / `set_adapter`), Gradio 4.44.1, FastAPI, Next.js 16.2.10, Colab 노트북

**Spec:** `docs/superpowers/specs/2026-12-01-demo-dataset-select-design.md`

## Global Constraints

- 데이터셋 이름은 `vqarad`, `slake`. 화면 표시는 `VQA-RAD`, `SLAKE`. 기본값은 설정된 것 중 앞의 것(`vqarad` 우선).
- 환경변수: `PHI35_ADAPTER_VQARAD`, `PHI35_ADAPTER_SLAKE`, `PHI35_ENTROPY_VQARAD`, `PHI35_ENTROPY_SLAKE`. 기존 `PHI35_ADAPTER` / `PHI35_ENTROPY` / `ENTROPY_THRESHOLD` 는 VQA-RAD 설정으로 계속 동작한다. 둘 다 있으면 데이터셋 이름이 붙은 쪽이 우선.
- 설정 검사는 모델 로드 전에 끝낸다.
- 팀 레포(`AIMS_basement`)는 수정하지 않는다. Next.js 화면은 바꾸지 않는다.
- 노트북의 저장된 실행 출력은 건드리지 않는다.
- 테스트는 pytest 없이 `python demo/tests/<파일>` 로 돌고, `AIMS_BASEMENT` 가 팀 레포를 가리켜야 한다.
- 커밋 · 푸시는 사용자가 요청할 때만 한다.
- `app/` 코드를 고치기 전에 `node_modules/next/dist/docs/` 의 해당 안내를 읽는다.

## Review Focus

1. 한 데이터셋만 설정함 → 그 하나만 선택지에 나오고 동작한다. (Task 1, 3)
2. 어댑터만 있고 엔트로피가 없음(또는 반대) → 어느 변수가 빠졌는지 알리며 모델 로드 전에 실패한다. (Task 1)
3. 두 데이터셋의 `entropy.json` 이 뒤바뀜 → 어댑터 이름 불일치 오류. (Task 1)
4. 설정하지 않았거나 모르는 데이터셋을 요청 → `ValueError`(API 400). 다른 어댑터로 조용히 답하지 않는다. (Task 2)
5. SLAKE 질문 직후 VQA-RAD 질문 → 어댑터와 임계값이 매 요청 함께 바뀐다. (Task 2)

---

### Task 1: 데이터셋 설정

**Files:**
- Create: `demo/datasets.py`
- Test: `demo/tests/test_datasets.py`

**Interfaces:**
- Consumes: `demo.pipeline.threshold_from_entropy(path, adapter_name)`
- Produces:
  - `DATASETS = ('vqarad', 'slake')`, `LABELS = {'vqarad': 'VQA-RAD', 'slake': 'SLAKE'}`
  - `Config = NamedTuple(adapter: str, threshold: float)`
  - `configured(env: Mapping[str, str]) -> dict[str, Config]` (`DATASETS` 순서)
  - `resolve(dataset: str | None, configs: dict) -> str`

- [ ] **Step 1: 실패하는 테스트 작성** (`test_pipeline.py` 처럼 `from _util import raises, run`; `entropy(d, adapter)` 는 40개 값 `i/10` 인 파일을 만드는 도우미)

```python
def test_both_datasets_get_their_own_adapter_and_threshold():
    # env: ADAPTER_VQARAD=/x/a-v, ADAPTER_SLAKE=/x/a-s/, 각 entropy 파일(slake 값은 i/100)
    assert list(c) == ['vqarad', 'slake']
    assert c['vqarad'] == ('/x/a-v', 3.8) and c['slake'] == ('/x/a-s/', 0.38)

def test_only_one_dataset():
    assert list(configured(slake_only_env)) == ['slake']
    assert resolve(None, configured(slake_only_env)) == 'slake'

def test_legacy_variables_mean_vqarad():
    c = configured({'PHI35_ADAPTER': '/x/a-v', 'ENTROPY_THRESHOLD': '1.5'})
    assert c == {'vqarad': ('/x/a-v', 1.5)}

def test_specific_variables_win_over_legacy():
    assert configured(both_env)['vqarad'].adapter == '/x/a-v'

def test_missing_half_names_the_variable():
    with raises(RuntimeError, match='PHI35_ENTROPY_SLAKE'): configured({'PHI35_ADAPTER_SLAKE': '/x/a-s'})
    with raises(RuntimeError, match='PHI35_ADAPTER_SLAKE'): configured({'PHI35_ENTROPY_SLAKE': 'e.json'})

def test_nothing_configured():
    with raises(RuntimeError, match='PHI35_ADAPTER_VQARAD'): configured({})

def test_swapped_entropy_files_are_rejected():
    with raises(ValueError, match='not comparable'): configured(swapped_env)

def test_resolve_rejects_unconfigured():
    with raises(ValueError, match='slake'): resolve('slake', {'vqarad': Config('a', 1.0)})
    with raises(ValueError): resolve('pathvqa', {'vqarad': Config('a', 1.0)})
```

- [ ] **Step 2:** `python demo/tests/test_datasets.py` → `ModuleNotFoundError: demo.datasets`
- [ ] **Step 3:** `demo/datasets.py` 구현. 어댑터 이름은 `os.path.basename(os.path.normpath(adapter))`. 빈 문자열은 미설정으로 본다.
- [ ] **Step 4:** 같은 명령 → `8 passed`

---

### Task 2: Engine 의 어댑터 전환

**Files:**
- Modify: `demo/run.py` (`gate_threshold` 삭제, 모듈 설명의 환경변수 갱신)
- Test: `demo/tests/test_run.py`

**Interfaces:**
- Consumes: Task 1 의 `configured`, `resolve`, `Config`
- Produces:
  - `Engine.configs: dict[str, Config]`, `Engine.use(dataset: str) -> None`
  - `run(image, question: str, answer_type: str = None, dataset: str = None) -> dict` — 결과에 `'dataset'` 추가

- [ ] **Step 1: 실패하는 테스트** (`demo.run._engine` 에 가짜 엔진을 넣는다. `test_pipeline.Engine` 에 `configs`, `use` 를 더한 것. 이미지는 `convert` 만 가진 가짜 객체)

```python
def test_each_request_switches_adapter_and_threshold():
    # configs: vqarad threshold 1.0, slake 3.0, entropy 2.0
    a = run(IMG, 'Q?', dataset='slake'); b = run(IMG, 'Q?', dataset='vqarad')
    assert engine.used == ['slake', 'vqarad']
    assert (a['dataset'], a['threshold'], a['gated']) == ('slake', 3.0, False)
    assert (b['dataset'], b['threshold'], b['gated']) == ('vqarad', 1.0, True)

def test_default_is_first_configured():
    assert run(IMG, 'Q?')['dataset'] == 'vqarad'

def test_unknown_dataset_does_not_answer():
    with raises(ValueError): run(IMG, 'Q?', dataset='pathvqa')
    assert engine.used == [] and engine.calls == []
```

- [ ] **Step 2:** `python demo/tests/test_run.py` → `dataset` 인자가 없어 실패
- [ ] **Step 3:** 구현. `Engine.__init__` 은 `configured(os.environ)` 을 가장 먼저 부른다. `model_lib.load` 에는 첫 데이터셋의 어댑터를 주고(peft 이름 `default`), 나머지는 `self.model.load_adapter(model_lib.resolve_adapter(path), adapter_name=<dataset>)` 뒤 `self.model.eval()`. `use` 는 `set_adapter` 로 바꾼다. `run` 은 lock 안에서 `resolve` → `use` → `run_pipeline`.
- [ ] **Step 4:** `test_run.py` → `3 passed`, `test_pipeline.py` 도 통과

---

### Task 3: 화면 · API · 점검 도구

**Files:**
- Modify: `demo/gradio_app.py`, `demo/serve.py`, `app/api/infer/route.ts`, `demo/check.py`
- Test: `demo/tests/test_app.py`

**Interfaces:**
- Consumes: `run(..., dataset=)`, `configured`, `LABELS`
- Produces: `gradio_app.dataset_choices(env) -> list[tuple[str, str]]` (표시, 값), `predict(image, question, answer_type, dataset)`; `/infer` 본문의 선택 항목 `dataset`; `python -m demo.check --dataset {vqarad,slake}`

- [ ] **Step 1: 실패하는 테스트** (`sys.modules['gradio']` 에 가짜 모듈을 넣고 import, `gradio_app.run` 을 가짜로 교체)

```python
def test_choices_show_only_configured():
    assert dataset_choices({'PHI35_ADAPTER': '/x/a', 'ENTROPY_THRESHOLD': '1'}) == [('VQA-RAD', 'vqarad')]

def test_predict_passes_dataset():
    predict(IMG, 'Q?', '자동', 'slake')
    assert calls == [('Q?', None, 'slake')]
```

- [ ] **Step 2:** `python demo/tests/test_app.py` → 실패
- [ ] **Step 3:** 구현
  - `gradio_app`: `gr.Radio(choices, value=첫 값, label='데이터셋')`. `build_app` 이 `dataset_choices(os.environ)` 을 쓴다.
  - `serve.InferRequest.dataset: Optional[str] = None` 을 `run` 에 전달.
  - `route.ts`: 본문의 `dataset` 이 있으면 백엔드로 그대로 보낸다. 목업 응답은 그대로.
  - `check.py`: `--dataset` (기본 `vqarad`), `--image-root` 는 vqarad 에만 필수, `--data-root` 기본 `/content/slake_data`. `load_split(dataset, 'test', image_root, data_root)` 와 `run(..., dataset=)`.
- [ ] **Step 4:** `test_app.py` → `2 passed`; `npm run lint`, `npm run build` 성공

---

### Task 4: 노트북과 README

**Files:**
- Modify: `demo/AIMS_VQA_Demo.ipynb`, `demo/README.md`

**Interfaces:**
- Consumes: Global Constraints 의 환경변수, Task 3 의 `--dataset`

- [ ] **Step 1:** 셀의 source 만 고친다 (README 셀 1~5 가 기준).
  - 설치: `body-aligner` 대신 `AIMS_prototype`(브랜치 `claude/epic-clarke-75vlav`)와 `AIMS_basement`; `pip uninstall -y bitsandbytes`; `%cd /content/AIMS_prototype`; 런타임 재시작 안내
  - 설정: `SHARED='/content/drive/MyDrive/AIMS_shared'`. 두 어댑터를 `/content/releases/<이름>` 으로 복사해 `release_manifest.py verify`. `uncertainty/phi35-{vqarad,slake}-eq4-v1/entropy.json`. `PHI35_BASE_DIR`, `PHI35_KB='/content/drive/MyDrive/phi35cfg_demo_kb'`. "없으면 1.5" 분기 삭제.
  - KB: `rag_assets/peir-roco-trainqa-v2-v1/` 의 특징 파일 3개를 `/content/kb_cache` 로 복사해 `--cache-dir` 로 쓴다. `--peir-dir /content/drive/MyDrive/ExpertCFG_replication`, 이미지 `vqa_rad/VQA_RAD Image Folder`.
  - 점검: 두 데이터셋 각각 `--dataset`, `--rag`, `--predictions`, `-n 20`.
  - 참고 표: 환경변수와 KB 형식(`kb.npz` + `kb.json`)을 코드대로.
- [ ] **Step 2:** README 의 설정 · 점검 · 파일 위치를 같은 내용으로 갱신. GPU 메모리와 어댑터 전환은 L4 미확인이라고 적는다.
- [ ] **Step 3: 검증** — 노트북이 JSON 으로 읽히고, `git diff` 에서 이번 변경이 `outputs` 를 바꾸지 않았는지 수정 전 사본과 비교. 코드 셀(`!`, `%` 줄 제외)이 `compile()` 을 통과. 테스트 5개 파일 전부 통과.
