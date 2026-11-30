"""FastAPI server wrapping demo/run.py.

Start:
  pip install -r demo/requirements.txt
  AIMS_BASEMENT=/path/to/aims_basement PHI35_KB=/path/to/kb uvicorn demo.serve:app --port 8000

For Colab with ngrok:
  !pip install pyngrok
  from pyngrok import ngrok
  import threading, uvicorn
  threading.Thread(target=lambda: uvicorn.run("demo.serve:app", port=8000), daemon=True).start()
  print(ngrok.connect(8000))
"""
import base64
import io

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title='AIMS VQA Backend')

app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_methods=['POST'],
    allow_headers=['*'],
)


class InferRequest(BaseModel):
    image: str    # base64-encoded image (empty string = no image)
    question: str


@app.post('/infer')
def infer(req: InferRequest):
    from PIL import Image
    from demo.run import run

    if not req.question.strip():
        raise HTTPException(status_code=400, detail='question is required')

    if req.image:
        try:
            image_bytes = base64.b64decode(req.image.split(',')[-1])
            image = Image.open(io.BytesIO(image_bytes)).convert('RGB')
        except Exception as e:
            raise HTTPException(status_code=400, detail=f'invalid image: {e}')
    else:
        # No image supplied: use a blank white 224×224 placeholder
        image = Image.new('RGB', (224, 224), (255, 255, 255))

    try:
        result = run(image, req.question)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    return result


@app.get('/health')
def health():
    return {'ok': True}
