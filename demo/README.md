# AIMS VQA 데모 백엔드

영상 한 장과 질문 하나에 대해 Baseline → 불확실성(식 4) → RAG → Expert-CFG 를 실행한다. 화면에서 VQA-RAD / SLAKE 를 고른다.
모델 · 생성 · 검색 · 하이라이트는 팀 레포의 `phi35cfg` 와 `common` 을 그대로 쓴다. 연구용이며 진단에 쓰지 않는다.

**사이트에 계속 연결해 두려면** Colab 이 아니라 Docker 로 켠다: [docker/README.md](../docker/README.md). 아래는 Colab 으로 돌릴 때(시험 · 임시)의 설명이다.

## Colab (L4 이상 GPU)

아래 셀은 [AIMS_VQA_Demo.ipynb](AIMS_VQA_Demo.ipynb) 와 같은 순서다. 노트북을 쓰면 따로 붙여 넣지 않아도 된다.

T4 는 평가 실행에서 CFG 생성 중 메모리가 부족했다.

```python
# 셀 1: 설치. 끝나면 '런타임 → 세션 다시 시작'
%cd /content
!git clone -b claude/epic-clarke-75vlav https://github.com/MinseongKim-dev/AIMS_prototype
!git clone https://github.com/MinseongKim-dev/AIMS_basement aims_basement
!python aims_basement/tools/fetch_author_assets.py
!pip install -q -r aims_basement/phi35/requirements.txt
!pip uninstall -y -q bitsandbytes
!pip install -q -r AIMS_prototype/demo/requirements.txt
```

```python
# 셀 2: 설정
from google.colab import drive
drive.mount('/content/drive')
import os, shutil
%cd /content/AIMS_prototype

SHARED = '/content/drive/MyDrive/AIMS_shared'
ADAPTERS = {'vqarad': 'phi35-vqarad-e10-s42-v1', 'slake': 'phi35-slake-e5-s42-v1'}
for name, release in ADAPTERS.items():
    shutil.copytree(f'{SHARED}/checkpoints/phi35/{release}', f'/content/releases/{release}', dirs_exist_ok=True)
    !python /content/aims_basement/tools/release_manifest.py verify --name {release} --path /content/releases/{release}
    os.environ[f'PHI35_ADAPTER_{name.upper()}'] = f'/content/releases/{release}'
    os.environ[f'PHI35_ENTROPY_{name.upper()}'] = f'{SHARED}/uncertainty/phi35-{name}-eq4-v1/entropy.json'

os.environ['AIMS_BASEMENT'] = '/content/aims_basement'
os.environ['PHI35_BASE_DIR'] = '/content/Phi-3.5-vision-instruct'
KB_DIR = '/content/drive/MyDrive/phi35cfg_demo_kb'
os.environ['PHI35_KB'] = KB_DIR
RAG_DIR = f'{SHARED}/rag_assets/peir-roco-trainqa-v2-v1'
IMAGE_ROOT = '/content/drive/MyDrive/vqa_rad/VQA_RAD Image Folder'
PEIR_DIR = '/content/drive/MyDrive/ExpertCFG_replication'
```

```python
# 셀 3: 지식베이스 만들기 (처음 한 번). 특징 캐시는 로컬로 복사해 쓴다
if not os.path.exists(KB_DIR + '/kb.npz'):
    os.makedirs('/content/kb_cache', exist_ok=True)
    for f in ('peir_text_feats_ours.npy', 'roco_train_text_feats.npy', 'roco_train_captions.json'):
        shutil.copy(f'{RAG_DIR}/{f}', f'/content/kb_cache/{f}')
    !python -m demo.kb --peir-dir "{PEIR_DIR}" --vqarad-img "{IMAGE_ROOT}" --cache-dir /content/kb_cache --out "{KB_DIR}"
```

```python
# 셀 4: 평가와 같은지 점검 (RAG 는 평가에 쓴 파일)
!python -m demo.check --dataset vqarad --image-root "{IMAGE_ROOT}" --rag "{RAG_DIR}/rag_vqarad_peir_roco_trainqa_v2.json" --predictions "{SHARED}/baselines/phi35-vqarad-baseline-ckpt257-v1/test_predictions.json" -n 20
!python -m demo.check --dataset slake --rag "{RAG_DIR}/rag_slake_peir_roco_trainqa_v2.json" --predictions "{SHARED}/baselines/phi35-slake-baseline-ckpt380-v1/test_predictions.json" -n 20
```

```python
# 셀 4-B (선택, 한 번): 웹 화면의 예시 영상. test 세트에서 데이터셋마다 closed 3 · open 3, 512px JPEG.
# examples.zip 을 레포의 public/examples/ 에 풀어 커밋한다. 특정 문항은 --idx 12 40 77
!python -m demo.export_examples --dataset vqarad --image-root "{IMAGE_ROOT}" -n 6
!python -m demo.export_examples --dataset slake -n 6
!zip -qr /content/examples.zip public/examples
```

```python
# 셀 5: 앱 (공개 URL 이 만들어진다. 환자를 식별할 수 있는 영상은 올리지 않는다)
from demo.gradio_app import launch
launch()
```

셀 4 를 실행한 뒤 같은 런타임에서 앱을 띄워도 모델은 다시 올라간다. 점검은 별도 프로세스에서 돈다.
`PHI35_KB` 를 설정하지 않으면 지식베이스 없이 Baseline 과 불확실성만 확인할 수 있다.

## 파일 위치 (`MyDrive/` 기준)

| 파일 | 위치 |
|---|---|
| 어댑터 | `AIMS_shared/checkpoints/phi35/<이름>/` |
| 베이스라인 예측 | `AIMS_shared/baselines/<이름>/test_predictions.json` |
| `entropy.json` | `AIMS_shared/uncertainty/phi35-<데이터셋>-eq4-v1/` |
| 검색 파일 · 특징 캐시 | `AIMS_shared/rag_assets/peir-roco-trainqa-v2-v1/` |
| PEIR 캡션 · 키워드 | `ExpertCFG_replication/` (팀 규칙상 `AIMS_shared` 에 올리지 않는다) |
| VQA-RAD 이미지 | `vqa_rad/VQA_RAD Image Folder/` (SLAKE 이미지는 자동으로 내려받는다) |
| 지식베이스 | `phi35cfg_demo_kb/` (셀 3 이 만든다) |

## 데이터셋 설정

`PHI35_ADAPTER_<VQARAD|SLAKE>` 와 `PHI35_ENTROPY_<VQARAD|SLAKE>` 를 짝으로 둔다. 하나만 설정하면 그 데이터셋만 화면에 나온다.
기반 모델은 한 번 올리고 어댑터를 전환한다. **두 어댑터를 올렸을 때의 GPU 메모리와 전환 결과는 L4 에서 아직 확인하지 않았다** (셀 4 로 확인).
`/infer` 의 `dataset` 은 선택 항목이다. 웹 화면에는 선택이 없어 첫 번째 설정(VQA-RAD)으로 답한다.

## 평가 파이프라인과 다른 점

| 항목 | 평가 | 데모 |
|---|---|---|
| 불확실성 게이트 | test 안에서 상위 5% | 같은 어댑터의 test 상위 5% 경곗값 이상 |
| 질문 유형 (closed / open) | 데이터셋 라벨 | 질문 형태로 추정, 화면에서 바꿀 수 있음 |
| 하이라이트 | 규칙 준수 행과 같음 | 같음. 정답이 없으므로 GT 주입 행은 해당 없음 |
| 전문가 주석 | 없음 | 없음 |

## 웹 앱 연결

```
uvicorn demo.serve:app --port 8000          # AIMS_BACKEND_URL 에 이 서버 주소
```

`AIMS_BACKEND_URL` 이 없으면 `app/api/infer` 는 **모델 없이 만든 예시 답**을 돌려준다.

## 테스트 (CPU)

```
AIMS_BASEMENT=/path/to/aims_basement python demo/tests/test_pipeline.py
AIMS_BASEMENT=/path/to/aims_basement python demo/tests/test_kb.py
AIMS_BASEMENT=/path/to/aims_basement python demo/tests/test_datasets.py
AIMS_BASEMENT=/path/to/aims_basement python demo/tests/test_run.py
AIMS_BASEMENT=/path/to/aims_basement python demo/tests/test_app.py
AIMS_BASEMENT=/path/to/aims_basement python demo/tests/test_export_examples.py
AIMS_BASEMENT=/path/to/aims_basement python demo/tests/test_preflight.py
AIMS_BASEMENT=/path/to/aims_basement python demo/tests/test_serve.py       # fastapi · httpx 가 없으면 건너뜀
AIMS_BASEMENT=/path/to/aims_basement python demo/tests/test_adapters.py    # torch · peft 가 없으면 건너뜀
```
