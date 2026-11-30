"""Pipeline logic with a fake engine (CPU). Run: python demo/tests/test_pipeline.py"""
import json
import tempfile
from pathlib import Path

from _util import raises, run

from demo.pipeline import guess_answer_type, run_pipeline, threshold_from_entropy  # noqa: E402

REFERENCE = 'Is there a mass in the liver? yes. The kidney is normal.'


class Engine:
    def __init__(self, entropy=2.0, hit=True, cfg_applied=True, error=None):
        self.h, self.hit, self.applied, self.error, self.calls = entropy, hit, cfg_applied, error, []

    def generate(self, image, question, reference=None, highlights=None, cfg=False):
        self.calls.append({'reference': reference, 'highlights': highlights, 'cfg': cfg})
        if cfg and self.error:
            raise self.error
        name = 'cfg' if cfg else 'rag' if reference else 'base'
        return {'prediction': name, 'cfg_applied': cfg and self.applied, 'highlight_tokens': 3 if cfg else 0}

    def entropy(self, image, question, prediction):
        assert prediction == 'base'
        return self.h

    def retrieve(self, image, question):
        if not self.hit:
            return None
        return {'caption': REFERENCE, 'similarity': 0.5, 'source': 'trainqa', 'highlights': ['mass']}


def test_confident_question_keeps_baseline():
    e = Engine(entropy=0.1)
    r = run_pipeline(None, 'Is there a mass in the liver?', e, threshold=1.0)
    assert not r['gated'] and r['rag_answer'] == r['cfg_answer'] == 'base' and len(e.calls) == 1
    assert r['retrieved_evidence'] is None and r['threshold'] == 1.0


def test_threshold_is_inclusive_and_missing_entropy_is_not_gated():
    assert run_pipeline(None, 'Q?', Engine(entropy=1.0), threshold=1.0)['gated']
    assert not run_pipeline(None, 'Q?', Engine(entropy=None), threshold=1.0)['gated']


def test_closed_question_highlights_matching_sentence():
    e = Engine()
    r = run_pipeline(None, 'Is there a mass in the liver?', e, threshold=1.0)
    assert r['answer_type'] == 'CLOSED' and r['highlights'] == ['Is there a mass in the liver?']
    assert (r['rag_answer'], r['cfg_answer']) == ('rag', 'cfg')
    assert e.calls[1] == {'reference': REFERENCE, 'highlights': None, 'cfg': False}
    assert e.calls[2] == {'reference': REFERENCE, 'highlights': r['highlights'], 'cfg': True}


def test_open_question_uses_retrieval_highlights_and_override_wins():
    assert run_pipeline(None, 'Where is the mass?', Engine(), threshold=1.0)['highlights'] == ['mass']
    r = run_pipeline(None, 'Where is the mass?', Engine(), threshold=1.0, answer_type='CLOSED')
    assert r['answer_type'] == 'CLOSED' and r['highlights'] != ['mass']


def test_without_knowledge_base_says_so():
    r = run_pipeline(None, 'Q?', Engine(hit=False), threshold=1.0)
    assert r['gated'] and r['retrieved_evidence'] is None and r['cfg_answer'] == 'base' and '검색' in r['note']


def test_guidance_not_applied_is_reported():
    r = run_pipeline(None, 'Where is the mass?', Engine(cfg_applied=False), threshold=1.0)
    assert r['cfg_applied'] is False and 'guidance' in r['note']


def test_model_errors_are_not_hidden():
    with raises(RuntimeError, match='out of memory'):
        run_pipeline(None, 'Q?', Engine(error=RuntimeError('CUDA out of memory')), threshold=1.0)


def test_guess_answer_type():
    assert guess_answer_type('Is there a mass?') == 'CLOSED'
    assert guess_answer_type('  does the picture contain liver?') == 'CLOSED'
    assert guess_answer_type('Which is smaller, liver or right kidney?') == 'CLOSED'
    assert guess_answer_type('Where is the mass?') == 'OPEN'
    assert guess_answer_type('What organ is shown?') == 'OPEN'


def _entropy_file(d, **over):
    data = {'dataset': 'vqarad', 'adapter': 'adapter-a', 'entropy': {str(i): i / 10 for i in range(40)}, **over}
    p = Path(d) / 'entropy.json'
    p.write_text(json.dumps(data), encoding='utf-8')
    return p


def test_threshold_is_the_lowest_selected_entropy():
    with tempfile.TemporaryDirectory() as d:
        assert threshold_from_entropy(_entropy_file(d), 'adapter-a') == 3.8      # top 5% of 40 = idx 38, 39


def test_threshold_rejects_another_adapter():
    with tempfile.TemporaryDirectory() as d:
        with raises(ValueError, match='adapter-a'):
            threshold_from_entropy(_entropy_file(d), 'adapter-b')


if __name__ == '__main__':
    run(globals())
