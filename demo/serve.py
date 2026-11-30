"""FastAPI server wrapping demo/run.py. The Next.js route app/api/infer calls it when AIMS_BACKEND_URL is set.

  uvicorn demo.serve:app --port 8000

A tunnel (ngrok etc.) makes the server public: there is no authentication.
"""
import base64
import io
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title='AIMS VQA Backend')

app.add_middleware(CORSMiddleware, allow_origins=['*'], allow_methods=['GET', 'POST'], allow_headers=['*'])


class InferRequest(BaseModel):
    image: str                          # base64 image, with or without a data: prefix
    question: str
    answer_type: Optional[str] = None   # 'OPEN' / 'CLOSED'; guessed when absent
    dataset: Optional[str] = None       # 'vqarad' / 'slake'; the first configured one when absent


@app.post('/infer')
def infer(req: InferRequest):
    from PIL import Image

    from .run import run

    if not req.question.strip():
        raise HTTPException(status_code=400, detail='question is required')
    if not req.image:
        raise HTTPException(status_code=400, detail='image is required')
    try:
        image = Image.open(io.BytesIO(base64.b64decode(req.image.split(',')[-1]))).convert('RGB')
    except Exception as e:
        raise HTTPException(status_code=400, detail=f'invalid image: {e}')
    try:
        return run(image, req.question.strip(), req.answer_type, req.dataset)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get('/health')
def health():
    return {'ok': True}
