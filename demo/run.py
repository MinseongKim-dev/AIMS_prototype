"""Single-question AIMS inference: Baseline → entropy gating → RAG → Expert-CFG.

Environment variables (set before import):
  AIMS_BASEMENT   path to the aims_basement repository root
  PHI35_BASE_DIR  path to a local microsoft/Phi-3.5-vision-instruct snapshot
                  (or leave unset to let phi35cfg download it from HF hub)
  PHI35_ADAPTER   HF id or local path of the LoRA adapter
                  (default: ecoxial2007/Phi-3.5V-Med)
  PHI35_KB        path to a directory containing kb.jsonl + kb_features.pt
                  (from phi3/phi3cfg/retrieval build; required for RAG/CFG)
  ENTROPY_THRESHOLD  float, default 1.5

Call run(image, question) where image is a PIL.Image.Image.
"""
import json
import os
import sys
from pathlib import Path
from typing import Any

_AIMS = os.environ.get('AIMS_BASEMENT', '')
if _AIMS:
    sys.path.insert(0, str(Path(_AIMS) / 'phi35'))
    sys.path.insert(0, str(Path(_AIMS) / 'phi3'))   # phi3cfg.retrieval for Encoder

ENTROPY_THRESHOLD = float(os.environ.get('ENTROPY_THRESHOLD', '1.5'))
_PHI35_ADAPTER = os.environ.get('PHI35_ADAPTER', 'ecoxial2007/Phi-3.5V-Med')
_PHI35_BASE_DIR = os.environ.get('PHI35_BASE_DIR', 'phi35_base')
_PHI35_KB = os.environ.get('PHI35_KB', '')

_cache: dict[str, Any] = {}


def _load():
    if 'model' in _cache:
        return
    import torch
    from phi35cfg.model import load
    model, processor, _ = load(_PHI35_BASE_DIR, _PHI35_ADAPTER)
    _cache['model'] = model
    _cache['processor'] = processor

    if _PHI35_KB:
        from phi3cfg.retrieval import Encoder
        kb_dir = Path(_PHI35_KB)
        _cache['kb_entries'] = [json.loads(line) for line in (kb_dir / 'kb.jsonl').read_text(encoding='utf-8').splitlines() if line.strip()]
        _cache['kb_features'] = torch.load(kb_dir / 'kb_features.pt', weights_only=True)
        _cache['encoder'] = Encoder()


def _search_kb(image, question, top_k=1):
    import tempfile
    import torch
    enc = _cache['encoder']
    feats = _cache['kb_features']
    entries = _cache['kb_entries']
    # Encoder.images() expects file paths; save PIL image to a temp file
    with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as f:
        tmp_path = f.name
        image.save(tmp_path)
    try:
        q_img = enc.images([tmp_path])        # (1, D)
    finally:
        Path(tmp_path).unlink(missing_ok=True)
    q_txt = enc.texts([question])             # (1, D)
    score = (feats['image'] @ q_img.T + feats['text'] @ q_txt.T).squeeze(-1)  # (N,)
    vals, idx = score.topk(min(top_k, len(entries)))
    return [{'caption': entries[int(i)]['caption'],
             'sentences': entries[int(i)].get('sentences', [entries[int(i)]['caption']]),
             'similarity': float(v)} for v, i in zip(vals, idx)]


def run(image, question: str) -> dict:
    """Run the full AIMS pipeline on a single (image, question) pair.

    Returns a dict matching the /api/infer response schema.
    """
    _load()
    model = _cache['model']
    processor = _cache['processor']

    from phi35cfg.generation import CFGConfig, answer_entropy, generate

    # 1. Baseline
    baseline_res = generate(model, processor, image, question)
    baseline_answer = baseline_res['prediction']

    # 2. Entropy (Eq. 4 — teacher forcing)
    entropy = answer_entropy(model, processor, image, question, baseline_answer)

    # 3. Gate
    gated = (entropy is not None) and (entropy >= ENTROPY_THRESHOLD)

    if not gated or 'encoder' not in _cache:
        return {
            'baseline_answer': baseline_answer,
            'uncertainty_score': entropy,
            'gated': False,
            'retrieved_evidence': None,
            'rag_answer': baseline_answer,
            'cfg_answer': baseline_answer,
        }

    # 4. Retrieve top-1
    hits = _search_kb(image, question, top_k=1)
    hit = hits[0]
    caption = hit['caption']
    sentences = hit['sentences']

    # 5. RAG
    rag_res = generate(model, processor, image, question, reference=caption)
    rag_answer = rag_res['prediction']

    # 6. Expert-CFG
    try:
        cfg_res = generate(model, processor, image, question,
                           reference=caption, highlights=sentences,
                           cfg=CFGConfig())
        cfg_answer = cfg_res['prediction']
    except RuntimeError:
        # authors' processor not installed → no highlight mask → fall back to RAG answer
        cfg_answer = rag_answer

    return {
        'baseline_answer': baseline_answer,
        'uncertainty_score': entropy,
        'gated': True,
        'retrieved_evidence': {'caption': caption, 'similarity': hit['similarity']},
        'rag_answer': rag_answer,
        'cfg_answer': cfg_answer,
    }
