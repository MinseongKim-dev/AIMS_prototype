"""Gradio callbacks without gradio or a model (CPU). Run: python demo/tests/test_app.py"""
import sys
import types

from _util import run

sys.modules['gradio'] = types.ModuleType('gradio')     # the callbacks under test do not touch it

from demo import gradio_app  # noqa: E402


def test_choices_show_only_configured():
    env = {'PHI35_ADAPTER': '/x/a', 'ENTROPY_THRESHOLD': '1'}
    assert gradio_app.dataset_choices(env) == [('VQA-RAD', 'vqarad')]


def test_predict_passes_dataset():
    calls = []

    def fake(image, question, answer_type, dataset):
        calls.append((question, answer_type, dataset))
        return {'baseline_answer': 'b', 'rag_answer': 'r', 'cfg_answer': 'c', 'uncertainty_score': 0.1,
                'threshold': 1.0, 'gated': False, 'retrieved_evidence': None, 'note': ''}

    gradio_app.run = fake
    gradio_app.predict(object(), ' Q? ', gradio_app.AUTO, 'slake')
    assert calls == [('Q?', None, 'slake')]


if __name__ == '__main__':
    run(globals())
