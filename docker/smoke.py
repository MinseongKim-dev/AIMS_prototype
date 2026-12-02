"""Check a running backend for real: wait until the model is loaded, answer example cases, time them.

  python docker/smoke.py --url http://127.0.0.1:8000 --token "$AIMS_API_TOKEN" --examples 6

Uses only the standard library, so it runs on the GPU host outside the container. The example cases come from
public/examples/examples.json (made by demo/export_examples.py). A gated question (the model is unsure) takes three
generations and is the slow case: its time is what the website's function time limit has to cover.
"""
import argparse
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

EXAMPLES = Path(__file__).resolve().parent.parent / 'public' / 'examples'
SLOW_SECONDS = 50       # Vercel's function limit depends on the plan: compare this with Settings > Functions


def call(url, token=None, body=None, timeout=300):
    """(status, parsed JSON or text). HTTP errors are returned, not raised."""
    headers = {'Content-Type': 'application/json'}
    if token:
        headers['Authorization'] = f'Bearer {token}'
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, headers=headers, method='POST' if body is not None else 'GET')
    try:
        with urllib.request.urlopen(request, timeout=timeout) as r:
            status, text = r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        status, text = e.code, e.read().decode()
    try:
        return status, json.loads(text)
    except ValueError:
        return status, text


def wait_ready(base, wait):
    deadline = time.time() + wait
    last = None
    while time.time() < deadline:
        try:
            status, health = call(f'{base}/health', timeout=10)
        except OSError as e:
            state = f'연결할 수 없음 ({e})'
            health = {}
        else:
            state = ('준비됨' if health.get('ready') else '모델 로드 중' if health.get('loading') else
                     f'오류: {health.get("error")}' if health.get('error') else '대기')
        if state != last:
            print(f'[{time.strftime("%H:%M:%S")}] /health: {state}', flush=True)
            last = state
        if health.get('ready'):
            return health
        if health.get('error'):
            sys.exit('모델을 불러오지 못했습니다. docker compose logs aims 를 확인하세요.')
        time.sleep(5)
    sys.exit(f'{wait}초 안에 준비되지 않았습니다. docker compose logs aims 를 확인하세요.')


def cases(count, dataset):
    index = EXAMPLES / 'examples.json'
    if not index.is_file():
        sys.exit(f'{index} 가 없습니다. 예시 영상을 먼저 올리거나 --image 와 --question 을 지정하세요.')
    entries = [e for e in json.loads(index.read_text(encoding='utf-8')) if not dataset or e['dataset'] == dataset]
    return entries[:count]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--url', default='http://127.0.0.1:8000')
    p.add_argument('--token', default=os.environ.get('AIMS_API_TOKEN'), help='default: $AIMS_API_TOKEN')
    p.add_argument('--wait', type=int, default=900, help='seconds to wait for the model (first start downloads about 8 GB)')
    p.add_argument('--examples', type=int, default=1, help='how many example cases to answer')
    p.add_argument('--dataset', choices=('vqarad', 'slake'), help='only examples of this dataset')
    a = p.parse_args()
    base = a.url.rstrip('/')

    health = wait_ready(base, a.wait)
    print(f'데이터셋: {", ".join(health.get("datasets") or []) or "?"}')

    if a.token:
        status, _ = call(f'{base}/infer', body={'image': 'x', 'question': 'x'})
        print(f'토큰 없이 /infer: HTTP {status} ' + ('(막힘, 정상)' if status == 401 else '← 401 이어야 합니다. AIMS_API_TOKEN 을 확인하세요'))
    else:
        print('토큰이 없어 인증 점검을 건너뜁니다')

    times, gated, failed = [], 0, 0
    for case in cases(a.examples, a.dataset):
        image = base64.b64encode((EXAMPLES / case['image']).read_bytes()).decode()
        body = {'image': image, 'question': case['question'], 'dataset': case['dataset'], 'answer_type': case['answer_type']}
        started = time.time()
        status, out = call(f'{base}/infer', a.token, body)
        seconds = time.time() - started
        if status != 200:
            failed += 1
            print(f'✗ {case["id"]}: HTTP {status} {out}')
            continue
        times.append(seconds)
        gated += bool(out['gated'])
        print(f'✓ {case["id"]} {seconds:5.1f}초  gated={out["gated"]}  H={out["uncertainty_score"]}  τ={out["threshold"]:.3f}')
        print(f'    질문: {case["question"]}  (데이터셋 정답: {case["answer"]})')
        print(f'    baseline: {out["baseline_answer"]}')
        if out['gated']:
            print(f'    w-RAG:    {out["rag_answer"]}')
            print(f'    CFG:      {out["cfg_answer"]}  (cfg_applied={out.get("cfg_applied")})')
            if out.get('retrieved_evidence'):
                print(f'    근거:     {out["retrieved_evidence"]["caption"][:100]}')

    if times:
        slowest = max(times)
        print(f'\n{len(times)}건 응답, 불확실(게이트 통과) {gated}건, 가장 느린 응답 {slowest:.1f}초')
        if not gated:
            print('게이트가 걸린 질문이 없어 가장 느린 경우(생성 3번)는 아직 재지 못했습니다. --examples 를 늘려 보세요.')
        elif slowest > SLOW_SECONDS:
            print(f'⚠ {SLOW_SECONDS}초보다 깁니다. Vercel 함수 시간 제한(Settings > Functions)보다 길면 사이트에서 시간 초과가 납니다.')
    sys.exit(1 if failed or not times else 0)


if __name__ == '__main__':
    main()
