"""FastAPI server wrapping demo/run.py. The Next.js route app/api/infer calls it when AIMS_BACKEND_URL is set.

  uvicorn demo.serve:app --port 8000          # one worker: the model lives in this process

Environment variables:
  AIMS_API_TOKEN      Bearer token required by /infer and /feedback (unset = open: local use only)
  AIMS_PRELOAD        1 (default): load the model in the background at start-up; 0: load on the first request
  AIMS_MAX_PENDING    requests running or waiting at once before answering 429 (default 3)
  AIMS_FEEDBACK_DIR   where /feedback appends feedback.jsonl (default /data/feedback)

The browser never calls this server (Vercel does), so there is no CORS. Images and questions are not written to disk.
"""
import base64
import hmac
import io
import json
import os
import threading
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

MAX_BODY = 5 * 1024 * 1024      # the page caps images at 3 MB; base64 makes that about 4 MB
RETRY_AFTER = '30'
METHODS = ('baseline', 'rag', 'cfg')

_state = {'ready': False, 'loading': False, 'error': None, 'datasets': []}
_pending = 0
_pending_lock = threading.Lock()
_feedback_lock = threading.Lock()


def _preload():
    try:
        from . import run as run_module
        engine = run_module.load()
        _state.update(ready=True, datasets=list(engine.configs))
    except Exception as e:                      # shown by /health and /infer; the process stays up
        _state['error'] = f'{type(e).__name__}: {e}'
    finally:
        _state['loading'] = False


@asynccontextmanager
async def lifespan(app):
    if os.environ.get('AIMS_PRELOAD', '1') != '0':
        _state['loading'] = True
        threading.Thread(target=_preload, daemon=True).start()
    yield


app = FastAPI(title='AIMS VQA Backend', lifespan=lifespan)


@app.middleware('http')
async def limit_body(request: Request, call_next):
    if request.method == 'POST':
        length = request.headers.get('content-length')
        if length is None:
            return JSONResponse({'detail': 'content-length is required'}, status_code=411)
        if not length.isdigit() or int(length) > MAX_BODY:
            return JSONResponse({'detail': 'request body is too large'}, status_code=413)
    return await call_next(request)


def require_token(authorization: Optional[str] = Header(None)):
    token = os.environ.get('AIMS_API_TOKEN')
    if not token:
        return
    supplied = authorization[len('Bearer '):] if authorization and authorization.startswith('Bearer ') else ''
    if not hmac.compare_digest(supplied.encode(), token.encode()):
        raise HTTPException(status_code=401, detail='unauthorized')


@contextmanager
def pending_slot():
    """GPU work is one request at a time: refuse new ones instead of letting a queue build until all time out."""
    global _pending
    limit = int(os.environ.get('AIMS_MAX_PENDING', '3'))
    with _pending_lock:
        if _pending >= limit:
            raise HTTPException(status_code=429, detail='busy: other requests are being processed',
                                headers={'Retry-After': '10'})
        _pending += 1
    try:
        yield
    finally:
        with _pending_lock:
            _pending -= 1


class InferRequest(BaseModel):
    image: str                                  # base64 image, with or without a data: prefix
    question: str = Field(max_length=2000)
    answer_type: Optional[str] = None           # 'OPEN' / 'CLOSED'; guessed when absent
    dataset: Optional[str] = None               # 'vqarad' / 'slake'; the first configured one when absent


@app.post('/infer', dependencies=[Depends(require_token)])
def infer(req: InferRequest):
    from PIL import Image

    from . import run as run_module

    if os.environ.get('AIMS_PRELOAD', '1') != '0' and not _state['ready']:
        if _state['error']:
            raise HTTPException(status_code=503, detail=f'model failed to load: {_state["error"]}')
        raise HTTPException(status_code=503, detail='model is loading', headers={'Retry-After': RETRY_AFTER})
    if not req.question.strip():
        raise HTTPException(status_code=400, detail='question is required')
    if not req.image:
        raise HTTPException(status_code=400, detail='image is required')
    try:
        image = Image.open(io.BytesIO(base64.b64decode(req.image.split(',')[-1]))).convert('RGB')
    except Exception as e:
        raise HTTPException(status_code=400, detail=f'invalid image: {e}')
    with pending_slot():
        try:
            return run_module.run(image, req.question.strip(), req.answer_type, req.dataset)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))


class Feedback(BaseModel):
    dataset: str = Field(max_length=40)
    method: str
    vote: int
    question: str = Field(max_length=2000)
    answer: str = Field(max_length=4000)


@app.post('/feedback', dependencies=[Depends(require_token)])
def feedback(item: Feedback):
    """One thumbs up / down for one answer. No image, nothing that identifies the person."""
    if item.method not in METHODS or item.vote not in (1, -1):
        raise HTTPException(status_code=400, detail='method must be baseline / rag / cfg and vote 1 or -1')
    record = {'ts': datetime.now(timezone.utc).isoformat(), **item.model_dump()}
    path = Path(os.environ.get('AIMS_FEEDBACK_DIR', '/data/feedback')) / 'feedback.jsonl'
    try:
        with _feedback_lock:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('a', encoding='utf-8') as f:
                f.write(json.dumps(record, ensure_ascii=False) + '\n')
    except OSError as e:
        raise HTTPException(status_code=503, detail=f'cannot store feedback: {e}')
    return {'ok': True}


@app.get('/health')
def health():
    """ok: the process is up. ready: the model is loaded (or loads on the first request)."""
    preload = os.environ.get('AIMS_PRELOAD', '1') != '0'
    return {'ok': True, 'ready': _state['ready'] or not preload, 'loading': _state['loading'],
            'datasets': _state['datasets'], 'error': _state['error']}
