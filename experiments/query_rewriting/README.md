# Query Rewriting 비교 실험

검색 질의를 **원문(A)** 으로 쓸 때와 **규칙 기반 재작성(B)** 으로 쓸 때를 비교한다. 설계안: `Query_Rewriting_Experiment_Design.pdf`(최종보고서 3.5절).

- B = 약어 정식 명칭 병기(`CXR` → `CXR (chest X-ray)`) + 임상 동의어 추가(문장 끝 괄호 한 번). 원문은 지우거나 바꾸지 않고 **끼워 넣기만** 한다.
- **모델에 넘기는 질문은 항상 원문**이다. 바뀌는 것은 검색에 쓰는 문장뿐이다.
- 같은 KB(PEIR 33,572 + ROCO 65,422 + train QA 723), 같은 BiomedCLIP union 검색, 같은 어댑터 · 엔트로피 게이트 · 디코딩. **검색 파일만 다르다.**
- 결과: 검색 지표, VQA 정확도(Δ B−A, 95% 쌍 부트스트랩), 부작용(의미 왜곡 수작업 검수 · 재작성 비용), Table 4 초안.

실행은 Colab(L4 이상 GPU)에서 한다: **`Query_Rewriting_Experiment.ipynb`** 를 위에서 아래로 실행하면 된다. 이 폴더의 코드는 GPU 없이 도는 분석 부분과 GPU가 필요한 부분(`accuracy run`)으로 나뉜다.

## 먼저 알아 둘 것 (해석 주의)

1. **효과가 거의 없을 가능성이 높다.** union 점수는 `max(영상 유사도, 질문 텍스트↔KB 텍스트)` 이고, 학습 QA는 영상↔영상으로 점수가 매겨진다. top-1이 학습 QA인 비율이 VQA-RAD 100% · SLAKE 99.9%, 같은 영상의 학습 QA가 top-1인 비율이 약 90%(406/451)다. 질문 텍스트가 순위에 닿는 경우가 드물다. 효과가 없으면 없다고 보고한다.
2. **재작성이 닿는 문항이 일부다.** 그래서 모든 비교를 "전체"와 "질의가 실제로 바뀐 문항"으로 나눠 낸다. 5% 게이트 파이프라인(RAG-5 · ExpertCFG-5)은 게이트에 걸린 문항(VQA-RAD 23 · SLAKE 53)만 달라질 수 있어서, 전체 평균은 구조적으로 희석되고 CI가 넓다. 게이트 행을 함께 본다.
3. **누출.** VQA-RAD test 영상 203장 중 189장이 train에도 있다. A와 B 어느 쪽에도 같은 영상의 학습 QA가 섞여 있으므로 `same-image top-1` 비율을 함께 보고한다. 이 효과와 "질의가 좋아져서 생긴 효과"는 구분해서 읽어야 한다.
4. **A도 새로 돌린다.** 팀 README의 수치는 다른 환경(transformers 5.x) 결과다. A와 B는 같은 Colab 세션(transformers 4.44.2)에서 돌려 비교하고, 이전 결과를 A로 재사용하지 않는다.
5. **규칙(`docs/RULES.md`)**: 재작성 규칙을 test 결과를 보고 고르면 relaxed가 된다. **사전은 결과를 보기 전에 동결**하고 sha256을 결과에 기록한다. 질문 문장만 쓰고 정답 · 검색된 캡션은 쓰지 않는다. `_gt` 행은 제외한다. 모든 행은 `rule: compliant`.

## 단계

| 단계 | 명령 (모두 `python -m experiments.query_rewriting.…`) | 출력 |
|---|---|---|
| 1 사전 스캔 | `scan --dataset vqarad --out scan_vqarad.json` | 약어 토큰의 사전 포함 여부, 자주 나오는 단어 · 구, 쓰이지 않는 항목 |
| 1' 시험 적용 | `rewrite --dataset vqarad --allow-draft` | 재작성된 문항 수 · 전후 예시 · 문항당 ms |
| 2 검색 | `retrieve --kb-dir KB --out-dir OUT --vqarad-image-root IMG --released-dir RAG_DIR` | `rag_<ds>_peir_roco_trainqa_v2_{A,B,TA,TB}.json`, `retrieval_<ds>.json`, `pairs_<ds>.json`, `parity_<ds>.json`, `meta_retrieval.json` |
| 3 검색 지표 | `metrics --out-dir OUT` | `metrics_<ds>.json` |
| 4 검수 시트 | `review sheet --out-dir OUT --dataset vqarad --n 40` | `review_<ds>.csv` → 사람이 `verdict` 기입 → `review summary --sheet …` |
| 5 정확도 실행 | `accuracy run --dataset vqarad --out-dir OUT --pipelines cfg5 rag5 …` | `OUT/runs/<ds>_<pipeline>_{A,B}.jsonl` (+ `.meta.json`), 이어받기 가능 |
| 6 정확도 분석 | `accuracy analyze --dataset vqarad --out-dir OUT --baseline … --entropy … --predictions-name …` | `accuracy_<ds>.json` |
| 7 표 | `table4 --out-dir OUT` | `table4.md`, `table4.csv` |

조건:

| 이름 | 검색 | 질의 문장 | 용도 |
|---|---|---|---|
| A | union | 원문 | 대조. 배포된 `rag_*_v2.json`과 top-1 · 하이라이트가 같아야 한다(패리티 관문, 99% 미만이면 중단) |
| B | union | 재작성 | 처리 |
| TA / TB | 텍스트 전용(질문 텍스트↔KB 텍스트만) | 원문 / 재작성 | 보조 팔. 질의 텍스트가 순위를 직접 정할 때의 효과. **검색 지표만**, 정확도 실행은 하지 않는다 |

파이프라인: `cfg5` = ExpertCFG-5(`--mode expert_cfg --top-percent 5`, 주표), `rag5` = RAG-5(`--mode rag --top-percent 5`), `rag100` = RAG-100(전 문항, 선택). γ는 코드 기본값 1.5, α=0.01, β=3, δ=log β+2. `--gamma 1.3` 으로 바꿀 수 있고 그때는 결과 폴더를 따로 쓴다.

## 지표 정의

- **Hit@1 / Hit@5 (open 문항만)**: 정규화(소문자 · 구두점 제거)한 정답이 top-1(top-5) 캡션에 **단어 경계로** 들어 있다. closed(yes/no)는 정답이 흔한 단어라 정의하지 않는다.
- **same-image top-1**: top-1 항목이 질문의 바로 그 영상의 학습 QA다(누출성 지름길).
- **top-1 변경률**: top-1 항목이 A와 다른 문항의 비율. **유사도**: 각 조건의 질의로 얻은 top-1의 검색 점수.
- **정확도**: 원래 Phi 채점(`common.vqa_scoring.score_phi`: open은 단어 recall 부분점수, closed는 정답 일치). 5% 파이프라인은 선택되지 않은 문항에 baseline 답을 그대로 쓴다(`phi35cfg.evaluate report`와 같다).
- **Δ(B−A)와 CI**: 같은 문항쌍의 점수 차이 평균(퍼센트 포인트)과 95% 쌍 부트스트랩 구간(10,000회, seed 0, `phi35cfg.evaluate.paired_ci`와 같은 식). `better / worse` 는 B가 점수를 높인 · 낮춘 문항 수.
- **부작용**: 재작성 시간(문항당 ms, `perf_counter`), API 호출 수(규칙 기반이라 0), 의미 왜곡 비율(검수 시트의 `distorted` 비율과 Wilson 95% 구간).

`accuracy analyze` 는 A 실행과 B 실행의 설정(어댑터 · 게이트 · γ 등)이 검색 파일 말고 다르면 비교를 거부하고, 실행 환경(transformers · peft · torch · GPU)이 다르면 경고를 결과에 남긴다.

## 재작성 사전

`lexicon/abbreviations.json`(약어 → 정식 명칭, 모호한 약어는 `excluded`), `lexicon/synonyms.json`(`match` → `add` 그룹). 현재 **draft**다. 검토(임상 검수자와 함께) 후 두 파일의 `status` 를 `approved` 로 바꿔 동결하면 `retrieve` · `rewrite` 가 sha256을 결과에 기록한다. 동결 전에는 `--allow-draft` 시험 실행만 된다. 한 질문에 추가되는 어구는 최대 4개, 한 그룹에서 최대 2개이고, 이미 질문에 있는 어구는 다시 붙이지 않는다. 결정적이어서 같은 입력은 항상 같은 출력이다.

## 테스트

GPU · 모델 없이 도는 스크립트 방식 테스트(가짜 인코더 + 합성 KB, 생성한 검색 파일은 실제 `phi35cfg.retrieval.load_retrieval` 로 읽어 본다).

```bash
export AIMS_BASEMENT=/path/to/aims_basement
for t in rewrite retrieve metrics accuracy review table4 notebook; do python experiments/query_rewriting/tests/test_$t.py; done
```

`test_notebook.py` 는 노트북의 모든 명령이 실제 CLI 인자와 맞는지, 전체 검색 실행에 `--allow-draft` 가 없는지를 확인한다.
