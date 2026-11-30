"""Baseline → entropy gating → RAG → Expert-CFG for one question. Model-free: the engine does the GPU work.

No ground truth exists for a live question, so highlights follow phi35cfg's compliant rule.
"""
import json
import re
from pathlib import Path

from . import _paths  # noqa: F401
from common.gating import select_top_percent
from phi35cfg.retrieval import compliant_highlights

ANSWER_TYPES = ('OPEN', 'CLOSED')
_CLOSED_START = re.compile(r'^\s*(is|are|am|was|were|does|do|did|can|could|has|have|had|will|would|should)\b', re.I)


def guess_answer_type(question):
    """CLOSED for yes/no openings and "A or B" choices, else OPEN. A heuristic: the datasets label this."""
    return 'CLOSED' if _CLOSED_START.search(question) or re.search(r'\bor\b', question, re.I) else 'OPEN'


def threshold_from_entropy(path, adapter_name, percent=5.0):
    """Lowest entropy among the top-percent test questions of an entropy.json made with the same adapter."""
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    if data.get('adapter') != adapter_name:
        raise ValueError(f'{Path(path).name} was computed with adapter {data.get("adapter")!r}, '
                         f'the loaded one is {adapter_name!r}: entropy values are not comparable')
    values = data['entropy']
    ordered = [values[k] for k in sorted(values, key=int)]
    return min(ordered[i] for i in select_top_percent(ordered, percent))


def run_pipeline(image, question, engine, threshold, answer_type=None):
    answer_type = answer_type or guess_answer_type(question)
    if answer_type not in ANSWER_TYPES:
        raise ValueError(f'answer_type must be one of {ANSWER_TYPES}, got {answer_type!r}')
    baseline = engine.generate(image, question)['prediction']
    entropy = engine.entropy(image, question, baseline)
    result = {
        'baseline_answer': baseline, 'uncertainty_score': entropy, 'threshold': threshold,
        'gated': entropy is not None and entropy >= threshold, 'answer_type': answer_type,
        'retrieved_evidence': None, 'highlights': [], 'cfg_applied': False,
        'rag_answer': baseline, 'cfg_answer': baseline, 'note': '',
    }
    if not result['gated']:
        return result
    hit = engine.retrieve(image, question)
    if hit is None:
        result['note'] = '검색 지식베이스가 없어 RAG · Expert-CFG 를 실행하지 않았습니다.'
        return result
    reference = hit['caption']
    highlights = compliant_highlights(question, answer_type, reference, hit['highlights'])
    rag = engine.generate(image, question, reference=reference)
    cfg = engine.generate(image, question, reference=reference, highlights=highlights, cfg=True)
    result.update(
        retrieved_evidence={'caption': reference, 'similarity': hit['similarity'], 'source': hit['source']},
        highlights=highlights, rag_answer=rag['prediction'], cfg_answer=cfg['prediction'],
        cfg_applied=bool(cfg['cfg_applied']))
    if not result['cfg_applied']:
        result['note'] = '강조할 말이 없어 guidance 없이 생성했습니다 (RAG 와 같은 입력).'
    return result
