"""Single-question AIMS inference on phi35cfg.

Environment variables (set before the first call):
  AIMS_BASEMENT      root of the team repository (phi35cfg, common)
  PHI35_ADAPTER      downstream LoRA folder, e.g. .../phi35-vqarad-e10-s42-v1   (required)
  PHI35_BASE_DIR     local folder of Phi-3.5-vision-instruct (downloaded if empty)
  PHI35_ENTROPY      entropy.json of the same adapter: the gate is its top-5% boundary
  ENTROPY_THRESHOLD  explicit gate instead of PHI35_ENTROPY
  PHI35_KB           folder made by `python -m demo.kb` (without it only the baseline runs)

run(image, question) takes a PIL image and returns the /api/infer response.
"""
import os
import threading

from . import _paths  # noqa: F401
from .pipeline import run_pipeline, threshold_from_entropy

_lock = threading.Lock()        # the CFG hooks live on the shared model: one request at a time
_engine = None


def gate_threshold(adapter):
    explicit = os.environ.get('ENTROPY_THRESHOLD')
    if explicit:
        return float(explicit)
    path = os.environ.get('PHI35_ENTROPY')
    if not path:
        raise RuntimeError('set PHI35_ENTROPY (entropy.json of this adapter) or ENTROPY_THRESHOLD')
    return threshold_from_entropy(path, os.path.basename(os.path.normpath(adapter)))


class Engine:
    def __init__(self):
        adapter = os.environ.get('PHI35_ADAPTER')
        if not adapter:
            raise RuntimeError('set PHI35_ADAPTER to the downstream LoRA folder')
        self.threshold = gate_threshold(adapter)              # settings are checked before the model loads
        self.kb = None
        kb_dir = os.environ.get('PHI35_KB')
        if kb_dir:
            from common.build_rag_testjson import Encoder
            from .kb import load_kb
            self.kb = (*load_kb(kb_dir), Encoder())
        from phi35cfg import model as model_lib
        base = os.environ.get('PHI35_BASE_DIR', 'Phi-3.5-vision-instruct')
        self.model, self.processor, self.meta = model_lib.load(base, adapter)

    def generate(self, image, question, reference=None, highlights=None, cfg=False):
        from phi35cfg import generation
        return generation.generate(self.model, self.processor, image, question, reference, highlights,
                                   generation.CFGConfig() if cfg else None)

    def entropy(self, image, question, prediction):
        from phi35cfg import generation
        return generation.answer_entropy(self.model, self.processor, image, question, prediction)

    def retrieve(self, image, question):
        if self.kb is None:
            return None
        from .kb import retrieve
        return retrieve(*self.kb, image, question)


def load():
    global _engine
    if _engine is None:
        _engine = Engine()
    return _engine


def run(image, question: str, answer_type: str = None) -> dict:
    """answer_type: 'OPEN' / 'CLOSED'; None guesses it from the question."""
    with _lock:
        engine = load()
        return run_pipeline(image.convert('RGB'), question, engine, engine.threshold, answer_type)
