"""Single-question AIMS inference on phi35cfg.

Environment variables (set before the first call):
  AIMS_BASEMENT      root of the team repository (phi35cfg, common)
  PHI35_ADAPTER_VQARAD, PHI35_ADAPTER_SLAKE
                     downstream LoRA folders, e.g. .../phi35-vqarad-e10-s42-v1   (at least one)
  PHI35_ENTROPY_VQARAD, PHI35_ENTROPY_SLAKE
                     entropy.json of each adapter: the gate is its top-5% boundary
  PHI35_ADAPTER, PHI35_ENTROPY, ENTROPY_THRESHOLD
                     older names for VQA-RAD only (see demo/datasets.py)
  PHI35_BASE_DIR     local folder of Phi-3.5-vision-instruct (downloaded if empty)
  PHI35_KB           folder made by `python -m demo.kb` (without it only the baseline runs)

run(image, question, answer_type, dataset) takes a PIL image and returns the /api/infer response.
"""
import os
import threading

from . import _paths  # noqa: F401
from .datasets import configured, resolve
from .pipeline import run_pipeline

_lock = threading.Lock()        # the CFG hooks live on the shared model: one request at a time
_engine = None


def load_extra_adapter(model, path, name):
    """Add a second LoRA adapter with the same weights as when it is loaded alone.

    peft 0.12 creates a new adapter's layers in the base dtype (bf16), loads into them and only then casts
    to fp32, so the weights are rounded. Loading again into the now-fp32 layers keeps them exact.
    """
    model.load_adapter(path, adapter_name=name)
    model.load_adapter(path, adapter_name=name)


class Engine:
    """One base model with one LoRA adapter per configured dataset."""

    def __init__(self):
        self.configs = configured(os.environ)                 # settings are checked before the model loads
        self.kb = None
        kb_dir = os.environ.get('PHI35_KB')
        if kb_dir:
            from common.build_rag_testjson import Encoder
            from .kb import load_kb
            self.kb = (*load_kb(kb_dir), Encoder())
        from phi35cfg import model as model_lib
        base = os.environ.get('PHI35_BASE_DIR', 'Phi-3.5-vision-instruct')
        first, *others = self.configs
        self.model, self.processor, self.meta = model_lib.load(base, self.configs[first].adapter)
        self.adapters = {first: 'default'}                    # dataset -> peft adapter name
        for name in others:
            load_extra_adapter(self.model, model_lib.resolve_adapter(self.configs[name].adapter), name)
            self.adapters[name] = name
        self.model.eval()

    def use(self, dataset):
        self.model.set_adapter(self.adapters[dataset])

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


def run(image, question: str, answer_type: str = None, dataset: str = None) -> dict:
    """answer_type: 'OPEN' / 'CLOSED'; None guesses it from the question.
    dataset: 'vqarad' / 'slake'; None takes the first configured one."""
    with _lock:
        engine = load()
        name = resolve(dataset, engine.configs)
        engine.use(name)
        result = run_pipeline(image.convert('RGB'), question, engine, engine.configs[name].threshold, answer_type)
        return {**result, 'dataset': name}
