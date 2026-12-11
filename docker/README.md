# AIMS 백엔드를 Docker 로 켜 두기

사이트(Vercel)가 Colab 없이 실제 모델 답을 보여 주려면, 모델 서버가 **GPU 한 곳에 계속 켜져 있고 고정된 HTTPS 주소**를 가져야 한다.
이 폴더와 레포 루트의 `Dockerfile` · `docker-compose.yml` 이 그 서버를 어느 GPU 에서든 같게 띄운다. 연구용이며 진단에 쓰지 않는다.

```
브라우저 ─▶ Vercel(Next.js)  ──Bearer 토큰──▶  https://<고정 주소>  ─▶  컨테이너 (GPU)
                                                                       Phi-3.5V + 어댑터 2개 + BiomedCLIP + KB
호스트 ./data  ◀── /data 로 마운트: adapters/ entropy/ kb/ feedback/ + 자동으로 받는 모델 · 저자 파일
```

> **상태**: 이 설정은 GPU 가 없는 환경에서 만들어 **이미지 빌드와 모델 실행은 아직 해 보지 못했다.** 서버 코드, 시작 점검, 사이트 연동은 가짜 서버로 시험했다.
> 처음 켠 호스트에서 아래 4번(`docker/smoke.py`)이 통과해야 동작한다고 볼 수 있다. 빌드가 실패하면 로그를 알려 주면 고친다.

## 0. 필요한 것

- **24GB 급 NVIDIA GPU** (L4 · A10 · RTX 3090 / 4090 · A100). 16GB T4 는 CFG 생성에서 메모리가 부족했다. 시작 점검이 20 GiB 미만이면 거부한다.
- NVIDIA 드라이버, Docker, [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html).
- 호스트가 HuggingFace · GitHub 로 나갈 수 있어야 한다(처음 켤 때 기반 모델 약 8GB, 저자 processor 파일, BiomedCLIP 을 받는다).
- 디스크 여유 약 40GB (이미지 + 모델 + 어댑터).

## 1. 호스트 고르기

| 호스트 | 방식 | 사이트에 줄 주소 |
|---|---|---|
| **직접 관리하는 머신 · VM** (연구실 서버, GPU VM) | `docker compose` (이 문서 그대로) | Cloudflare 이름 터널 또는 ngrok 고정 도메인 (5번) |
| **컨테이너형 임대 GPU** (이미지를 올려 파드로 띄우는 곳) | compose 를 못 쓴다. 이미지를 레지스트리에 올리고 호스트에서 그 이미지를 실행 (아래 B) | 호스트가 주는 8000 포트용 HTTPS 주소 |

비용 · 재고는 그때그때 달라 여기에 적지 않는다. 확인할 것: 24GB 이상 GPU, 디스크 볼륨(`/data`) 유지, 고정된 HTTPS 주소.

**B. 컨테이너형 호스트**: `docker build -t <레지스트리>/aims-vqa-backend:1 .` → `docker push` (이미지에는 모델 · 저자 파일 · 비공개 파일이 없지만
우리 코드가 들어 있으니 **비공개 레지스트리** 권장). 호스트에서 이 이미지를 쓰고, 볼륨을 `/data` 에 붙이고, 환경변수 `AIMS_API_TOKEN` 을 넣는다
(나머지 경로는 이미지 기본값). 8000 포트를 HTTPS 로 열어 달라고 설정한다.

## 2. `data/` 폴더 만들기 (A: compose)

레포 루트에 `data/` 를 만들고 아래처럼 채운다. 이 폴더는 `.gitignore` 로 제외되어 있다 — **커밋하지 않는다.**

```
data/
  adapters/phi35-vqarad-e10-s42-v1/   adapter_config.json, adapter_model.safetensors
  adapters/phi35-slake-e5-s42-v1/     adapter_config.json, adapter_model.safetensors
  entropy/vqarad/entropy.json
  entropy/slake/entropy.json
  kb/                                  kb.npz, kb.json
```

| 파일 | 공유 Drive `AIMS_shared` 에서 |
|---|---|
| 어댑터 | `checkpoints/phi35/phi35-vqarad-e10-s42-v1/`, `checkpoints/phi35/phi35-slake-e5-s42-v1/` 폴더째 |
| 엔트로피 | `uncertainty/phi35-vqarad-eq4-v1/entropy.json`, `uncertainty/phi35-slake-eq4-v1/entropy.json` |
| 지식베이스 | Colab 노트북 셀 3 이 만든 `MyDrive/phi35cfg_demo_kb/` 의 `kb.npz`, `kb.json` |

Drive 에서 내려받아 호스트로 옮긴다(웹에서 다운로드 후 `scp` · `rsync` 등). 자격 증명은 어디에도 두지 않는다.
`entropy.json` 안의 `adapter` 값은 어댑터 폴더 이름과 같아야 한다 — 다르면 시작 점검이 거부한다(다른 어댑터의 엔트로피로 기준을 잡는 실수 방지).

데이터셋 하나만 서비스하려면 compose 의 `environment` 에 그 데이터셋의 `PHI35_ADAPTER_<이름>` 과 `PHI35_ENTROPY_<이름>` 을 **둘 다** `""` 로 둔다.

## 3. 켜기 (A: compose)

```bash
cp docker/.env.example docker/.env
openssl rand -hex 32                 # 나온 값을 docker/.env 의 AIMS_API_TOKEN 에 적는다 (Vercel 에도 같은 값을 넣는다)
docker compose --env-file docker/.env up -d --build
docker compose --env-file docker/.env logs -f aims
```

처음에는 기반 모델(약 8GB) 등을 받느라 몇 분 걸린다. 로그에서 `시작 점검 통과` 가 나오고, 모델이 올라오면 `/health` 의 `ready` 가 `true` 가 된다.
점검이 막히면 무엇이 없는지 한국어로 나온다:

| 메시지 | 조치 |
|---|---|
| GPU 를 찾지 못했습니다 | 드라이버 · NVIDIA Container Toolkit 설치, `docker run --gpus all ... nvidia-smi` 로 확인 |
| 메모리 N GiB: 20 GiB 이상이 필요합니다 | 더 큰 GPU. 그래도 시험하려면 `AIMS_ALLOW_SMALL_GPU=1` (CFG 에서 메모리 부족 가능) |
| 어댑터 폴더에 … 가 없습니다 / 매니페스트와 다릅니다 | `data/adapters/…` 를 다시 복사 (복사가 중간에 끊겼을 수 있다) |
| entropy values are not comparable | `entropy.json` 이 다른 어댑터의 것 — 이름이 맞는 파일로 교체 |
| 지식베이스 폴더에 … 가 없습니다 | `data/kb/` 에 `kb.npz`, `kb.json` |

## 4. 실제로 되는지 확인 — `docker/smoke.py`

호스트에서(파이썬만 있으면 된다):

```bash
python docker/smoke.py --url http://127.0.0.1:8000 --token "<AIMS_API_TOKEN>" --examples 6
```

모델이 준비될 때까지 기다린 뒤, 토큰 없는 요청이 막히는지 보고, `public/examples` 의 예시 6건에 답하며 시간을 잰다.
**불확실한(gated) 질문**은 생성을 세 번 하므로 가장 느리다. 이 시간이 Vercel 함수 시간 제한보다 길면 사이트에서 시간 초과가 난다
(제한은 요금제마다 다르다: Vercel 프로젝트 Settings → Functions 에서 확인. 코드는 60초로 설정해 두었다 — `app/api/infer/route.ts`).
게이트가 걸린 질문이 한 건도 없으면 `--examples` 를 늘리거나 `--dataset` 으로 바꿔 본다.

## 5. 사이트(Vercel)에 연결하기

Vercel 은 인터넷에서 돌기 때문에 서버가 **공개 HTTPS 주소**를 가져야 한다. 브라우저가 아니라 Vercel 서버가 부르므로, 주소와 토큰은 서버 전용 환경변수로만 둔다.

**주소는 바뀌지 않아야 한다.** Vercel 환경변수를 바꾸면 재배포가 필요하다. 재시작마다 바뀌는 주소(Cloudflare 임시 터널, Colab ngrok)는 쓰지 않는다.

- **임대 GPU**: 호스트가 주는 8000 포트용 HTTPS 주소를 그대로 쓴다.
- **연구실 머신, 도메인이 있을 때 — Cloudflare 이름 터널(무료)**: Cloudflare Zero Trust → Networks → Tunnels 에서 터널을 만들고 토큰을 복사 →
  Public Hostname 의 서비스를 `http://aims:8000` 으로 → 토큰을 `docker/.env` 의 `TUNNEL_TOKEN` 에 → `docker compose --env-file docker/.env --profile tunnel up -d`.
- **연구실 머신, 도메인이 없을 때 — ngrok 무료 고정 도메인 1개**: 호스트에서 `ngrok http --url=<내 고정 도메인> 8000` (옵션 이름은 ngrok 버전에 따라 `--domain` 일 수 있다). 서버 토큰이 있으니 주소가 알려져도 GPU 를 쓸 수 없다.
  호스트에서 직접 돌리는 대신 `docker/.env` 에 `NGROK_AUTHTOKEN` · `NGROK_DOMAIN` 을 적고 `--profile ngrok` 으로 컨테이너로 띄울 수도 있다(아래 6-B). 같은 도메인은 한 곳에서만 쓸 수 있으니 호스트의 ngrok 프로세스는 끈다.

그다음 Vercel 대시보드 → Settings → Environment Variables 에 **Production 과 Preview** 로:

| 이름 | 값 |
|---|---|
| `AIMS_BACKEND_URL` | 위의 고정 HTTPS 주소 (끝의 `/` 없이) |
| `AIMS_BACKEND_TOKEN` | `docker/.env` 의 `AIMS_API_TOKEN` 과 같은 값 (`NEXT_PUBLIC_` 을 붙이지 않는다) |

저장 후 **재배포**하면 사이트 위쪽에 `분석 서버 연결됨` 이 표시된다. `모델을 불러오는 중` 이면 1~3분 기다린다. `분석 서버 꺼짐` 이면 서버나 주소를 확인한다.
의사들이 누른 +1 / −1 은 이 서버의 `data/feedback/feedback.jsonl` 에 쌓인다(Vercel 은 파일을 쓸 수 없다). 영상과 질문은 디스크에 쓰지 않는다.

## 6. 운영

```bash
docker compose --env-file docker/.env ps                 # 상태 (healthy 가 되면 모델이 올라온 것)
docker compose --env-file docker/.env logs -f aims
docker compose --env-file docker/.env restart aims        # 다시 시작 (모델을 다시 올리느라 1~3분)
git pull && docker compose --env-file docker/.env up -d --build    # 코드 갱신
tail -n 20 data/feedback/feedback.jsonl                   # 모인 평가
```

서버는 한 번에 한 질문만 처리한다. 이미 3건이 처리 중이거나 기다리면 `다른 요청을 처리하는 중입니다` 로 거절한다(`AIMS_MAX_PENDING` 로 바꿀 수 있다).

## 6-B. 하루만 켜기 — VM 은 평소에 꺼 두고 그날만 켜기

GPU VM 요금은 **켜져 있는 시간**에 붙는다. 사이트를 발표 당일 같은 하루만 쓴다면 그 전에는 VM 을 꺼 둔다. Vercel 이 ngrok 고정 도메인을 부르므로 VM 의 외부 IP 가 바뀌어도 사이트 설정은 그대로다.

**한 번만 해 두기** (VM 이 켜져 있을 때)

```bash
# docker/.env 에 NGROK_AUTHTOKEN, NGROK_DOMAIN(https:// 없이, Vercel 의 AIMS_BACKEND_URL 과 같은 도메인) 을 적는다
docker compose --env-file docker/.env --profile ngrok up -d --build
systemctl is-enabled docker        # enabled 여야 VM 이 부팅될 때 Docker 가 함께 올라온다
```

`aims` 와 `ngrok` 둘 다 `restart: unless-stopped` 라서, 이후에는 **VM 을 켜기만 하면** 컨테이너와 터널이 저절로 올라온다(SSH 불필요).
호스트에서 따로 돌리던 `ngrok` 프로세스가 있으면 끈다.

**꺼 두기 전에**

1. `data/` 를 백업한다: `adapters/`, `entropy/`, `kb/`, `feedback/feedback.jsonl` (기반 모델 · `hf/` · `assets/` 는 다시 받을 수 있다).
2. 결제 화면에서 남은 크레딧과 **만료일**을 확인한다. 무료 체험 계정은 크레딧이 소진되거나 기간이 끝나면 리소스가 멈추거나 삭제될 수 있다.
   22일 전에 그럴 수 있다면 유료 결제 계정으로 전환한다(남은 크레딧은 만료일까지 유지된다고 안내되어 있다).
3. VM 을 **중지(stop)** 한다. GPU · CPU 요금이 멈추고 디스크 요금만 남는다. **삭제**하면 디스크까지 지워지니 22일까지는 중지만 한다.

**전날 저녁 — 켜기와 점검**

1. VM 시작 → 몇 분 뒤 `docker compose --env-file docker/.env ps` 에서 `aims` 가 `healthy` (모델 로딩에 1~3분, 처음 켠 뒤에는 더 걸릴 수 있다).
2. `python docker/smoke.py --url https://<NGROK_DOMAIN> --token "<AIMS_API_TOKEN>" --examples 6` (4번과 같다. 주소만 공개 도메인).
3. 사이트에 `분석 서버 연결됨` 이 보이는지 확인한다.

**당일 이후**: 7번 절차로 정리하고 VM 을 중지하거나 삭제한다.
하루 비용은 GCP 가격 계산기에서 VM 지역의 L4 시간당 요금 × 켜 둘 시간으로 본다. 스팟(선점형) VM 은 싸지만 발표 도중 회수될 수 있어 권하지 않는다.

## 7. 12월 22일에 끝낼 때

1. `docker compose --env-file docker/.env down` (컨테이너 중지 · 삭제. `data/` 는 남는다)
2. 임대 GPU 라면 파드 · 인스턴스를 **해지**하고 볼륨 요금도 확인한다.
3. 터널을 썼다면 Cloudflare · ngrok 에서 터널 / 도메인을 지운다.
4. `AIMS_API_TOKEN` 을 폐기하고, Vercel 의 `AIMS_BACKEND_URL` · `AIMS_BACKEND_TOKEN` 을 지운 뒤 재배포(사이트는 다시 예시 답 모드가 된다).
5. `data/feedback/feedback.jsonl` 을 내려받아 보관한다.
6. 어댑터 · KB 사본이 든 `data/` 를 지운다.

## 개인정보 · 보안 메모

- 서버 토큰은 사이트(Vercel 서버)만 안다. 토큰이 없으면 `/infer`, `/feedback` 은 401 이다. 토큰은 사이트의 의사 개인 인증이 아니다 — 사이트 자체를 제한하려면 Vercel 의 비밀번호 보호 등을 따로 켠다.
- 영상 · 질문은 메모리에서만 처리하고 디스크 · 로그에 남기지 않는다. 피드백에는 영상이 없다.
- 컨테이너는 root 로 돈다(볼륨 권한 문제를 피하려는 선택). 8000 포트는 `127.0.0.1` 에만 열려 있다.
- 이미지에는 저자 파일 · 모델 가중치 · 비공개 파일이 없다. 저자 레포는 라이선스가 없어 시작할 때 고정 커밋에서 받는다.
