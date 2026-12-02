"""The HTTP server without a model (CPU, fake `run`): token, warm-up state, size and queue limits, feedback.

Needs fastapi, httpx and Pillow; skipped without them. Run: python demo/tests/test_serve.py
"""
import base64
import contextlib
import io
import json
import os
import tempfile
import threading

from _util import run

try:
    from fastapi.testclient import TestClient
    from PIL import Image
except ImportError as e:
    print(f'skipped: {e}')
    raise SystemExit(0)

from demo import run as run_module  # noqa: E402
from demo import serve  # noqa: E402

IMAGE = io.BytesIO()
Image.new('RGB', (8, 8), (90, 90, 90)).save(IMAGE, 'PNG')
B64 = base64.b64encode(IMAGE.getvalue()).decode()
BODY = {'image': B64, 'question': 'Is the heart enlarged?', 'dataset': 'vqarad'}
ANSWER = {'baseline_answer': 'b', 'rag_answer': 'r', 'cfg_answer': 'c', 'uncertainty_score': 0.1, 'threshold': 1.0,
          'gated': False, 'retrieved_evidence': None, 'note': ''}


@contextlib.contextmanager
def server(fake=None, **env):
    """A client with `env` set, serve's state reset and demo.run.run replaced."""
    keys = ['AIMS_API_TOKEN', 'AIMS_PRELOAD', 'AIMS_MAX_PENDING', 'AIMS_FEEDBACK_DIR']
    saved = {k: os.environ.pop(k, None) for k in keys}
    os.environ.update({'AIMS_PRELOAD': '0', **env})
    serve._state.update(ready=False, loading=False, error=None, datasets=[])
    real = run_module.run
    run_module.run = fake or (lambda image, question, answer_type, dataset: dict(ANSWER))
    try:
        yield TestClient(serve.app)
    finally:
        run_module.run = real
        for k in keys:
            os.environ.pop(k, None)
            if saved[k] is not None:
                os.environ[k] = saved[k]


def test_open_without_a_token_and_closed_with_one():
    with server() as c:
        assert c.post('/infer', json=BODY).status_code == 200
    with server(AIMS_API_TOKEN='s3cret') as c:
        assert c.post('/infer', json=BODY).status_code == 401
        assert c.post('/infer', json=BODY, headers={'Authorization': 'Bearer wrong'}).status_code == 401
        assert c.post('/infer', json=BODY, headers={'Authorization': 's3cret'}).status_code == 401
        ok = c.post('/infer', json=BODY, headers={'Authorization': 'Bearer s3cret'})
        assert ok.status_code == 200 and ok.json()['cfg_answer'] == 'c'
        assert c.get('/health').status_code == 200          # the health check needs no token


def test_not_ready_until_the_model_is_loaded():
    with server(AIMS_PRELOAD='1') as c:
        serve._state['loading'] = True
        r = c.post('/infer', json=BODY)
        assert r.status_code == 503 and r.headers['retry-after'] and 'loading' in r.json()['detail']
        assert c.get('/health').json() == {'ok': True, 'ready': False, 'loading': True, 'datasets': [], 'error': None}
        serve._state.update(loading=False, error='OSError: no kb')
        assert 'no kb' in c.post('/infer', json=BODY).json()['detail']
        serve._state.update(error=None, ready=True, datasets=['vqarad'])
        assert c.post('/infer', json=BODY).status_code == 200
        assert c.get('/health').json()['datasets'] == ['vqarad']
    with server(AIMS_PRELOAD='0') as c:                      # lazy load: ready from the start
        assert c.get('/health').json()['ready'] is True


def test_bad_requests():
    with server() as c:
        assert c.post('/infer', json={**BODY, 'question': '  '}).status_code == 400
        assert c.post('/infer', json={**BODY, 'image': ''}).status_code == 400
        assert c.post('/infer', json={**BODY, 'image': 'bm90IGFuIGltYWdl'}).status_code == 400
        assert c.post('/infer', json={**BODY, 'question': 'x' * 2001}).status_code == 422
    def refuse(*a):
        raise ValueError("dataset 'slake' is not set up")
    with server(refuse) as c:
        r = c.post('/infer', json=BODY)
        assert r.status_code == 400 and 'slake' in r.json()['detail']
    def crash(*a):
        raise RuntimeError('cuda out of memory')
    with server(crash) as c:
        r = c.post('/infer', json=BODY)
        assert r.status_code == 500 and 'out of memory' in r.json()['detail']


def test_body_size_limit():
    with server() as c:
        r = c.post('/infer', content=b'x' * (serve.MAX_BODY + 1), headers={'Content-Type': 'application/json'})
        assert r.status_code == 413
        assert c.post('/infer', json=BODY).status_code == 200


def test_busy_server_answers_429():
    started, release = threading.Event(), threading.Event()

    def slow(*a):
        started.set()
        release.wait(5)
        return dict(ANSWER)

    with server(slow, AIMS_MAX_PENDING='1') as c:
        first = []
        t = threading.Thread(target=lambda: first.append(c.post('/infer', json=BODY)))
        t.start()
        assert started.wait(5)
        busy = TestClient(serve.app).post('/infer', json=BODY)
        assert busy.status_code == 429 and busy.headers['retry-after']
        release.set()
        t.join(5)
        assert first[0].status_code == 200
        assert c.post('/infer', json=BODY).status_code == 200    # the slot was given back


def test_feedback_is_appended_without_an_image():
    item = {'dataset': 'vqarad', 'method': 'cfg', 'vote': 1, 'question': 'Q?', 'answer': 'A'}
    with tempfile.TemporaryDirectory() as d:
        with server(AIMS_FEEDBACK_DIR=d, AIMS_API_TOKEN='t') as c:
            assert c.post('/feedback', json=item).status_code == 401
            h = {'Authorization': 'Bearer t'}
            assert c.post('/feedback', json=item, headers=h).json() == {'ok': True}
            assert c.post('/feedback', json={**item, 'vote': -1, 'method': 'rag'}, headers=h).status_code == 200
            assert c.post('/feedback', json={**item, 'vote': 0}, headers=h).status_code == 400
            assert c.post('/feedback', json={**item, 'method': 'other'}, headers=h).status_code == 400
        with open(os.path.join(d, 'feedback.jsonl'), encoding='utf-8') as f:
            lines = [json.loads(line) for line in f]
    assert [(r['method'], r['vote']) for r in lines] == [('cfg', 1), ('rag', -1)]
    assert set(lines[0]) == {'ts', 'dataset', 'method', 'vote', 'question', 'answer'}


def test_feedback_that_cannot_be_stored_is_reported():
    with tempfile.NamedTemporaryFile() as f:                  # a file where the folder should be
        with server(AIMS_FEEDBACK_DIR=f.name) as c:
            r = c.post('/feedback', json={'dataset': 'slake', 'method': 'rag', 'vote': 1, 'question': 'Q', 'answer': 'A'})
            assert r.status_code == 503


if __name__ == '__main__':
    run(globals())
