# AIMS VQA 데모 백엔드

영상 한 장과 질문 하나에 대해 Baseline → 불확실성(식 4) → RAG → Expert-CFG 를 실행한다.
모델 · 생성 · 검색 · 하이라이트는 팀 레포의 `phi35cfg` 와 `common` 을 그대로 쓴다. 연구용이며 진단에 쓰지 않는다.

## Colab (L4 이상 GPU)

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
ADAPTER_NAME = 'phi35-vqarad-e10-s42-v1'
shutil.copytree(f'{SHARED}/checkpoints/phi35/{ADAPTER_NAME}', f'/content/releases/{ADAPTER_NAME}', dirs_exist_ok=True)
!python /content/aims_basement/tools/release_manifest.py verify --name {ADAPTER_NAME} --path /content/releases/{ADAPTER_NAME}

os.environ['AIMS_BASEMENT'] = '/content/aims_basement'
os.environ['PHI35_ADAPTER'] = f'/content/releases/{ADAPTER_NAME}'
os.environ['PHI35_BASE_DIR'] = '/content/Phi-3.5-vision-instruct'
os.environ['PHI35_ENTROPY'] = f'{SHARED}/uncertainty/phi35-vqarad-eq4-v1/entropy.json'   # 없으면 평가 결과 폴더의 entropy.json
os.environ['PHI35_KB'] = '/content/drive/MyDrive/phi35cfg_demo_kb'
IMAGE_ROOT = '/content/drive/MyDrive/vqa_rad/VQA_RAD Image Folder'
PEIR_DIR = '/content/drive/MyDrive/ExpertCFG_replication'
```

```python
# 셀 3: 지식베이스 만들기 (처음 한 번)
if not os.path.exists(os.environ['PHI35_KB'] + '/kb.npz'):
    !python -m demo.kb --peir-dir "{PEIR_DIR}" --vqarad-img "{IMAGE_ROOT}" --cache-dir /content/drive/MyDrive/phi35cfg_demo_kb/cache --out "$PHI35_KB"
```

```python
# 셀 4: 평가와 같은지 점검 (RAG 는 평가에 쓴 파일)
!python -m demo.check --image-root "{IMAGE_ROOT}" --rag "{PEIR_DIR}/rag_vqarad_peir_roco_trainqa_v2.json" --predictions "{SHARED}/baselines/phi35-vqarad-baseline-ckpt257-v1/test_predictions.json" -n 20
```

```python
# 셀 5: 앱 (공개 URL 이 만들어진다. 환자를 식별할 수 있는 영상은 올리지 않는다)
from demo.gradio_app import launch
launch()
```

셀 4 를 실행한 뒤 같은 런타임에서 앱을 띄워도 모델은 다시 올라간다. 점검은 별도 프로세스에서 돈다.
`PHI35_KB` 를 설정하지 않으면 지식베이스 없이 Baseline 과 불확실성만 확인할 수 있다.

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
```
