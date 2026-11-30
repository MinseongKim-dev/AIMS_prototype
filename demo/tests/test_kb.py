"""Knowledge base save / load and parity with the evaluation retrieval (CPU, fake features).
Run: python demo/tests/test_kb.py"""
import tempfile

import numpy as np
from PIL import Image
from _util import raises, run

from common.build_rag_testjson import KB, rows_with_rag  # noqa: E402
from demo.kb import load_kb, retrieve, save_kb  # noqa: E402

RNG = np.random.default_rng(0)


def _unit(n):
    x = RNG.normal(size=(n, 8)).astype(np.float32)
    return x / np.linalg.norm(x, axis=1, keepdims=True)


class Encoder:
    def __init__(self):
        self.q_img, self.q_txt = _unit(1), _unit(1)

    def images(self, files):
        assert Image.open(files[0]).size == (4, 4)
        return self.q_img

    def text(self, texts):
        return self.q_txt


def _kb():
    kb = KB()
    kb.add([f'liver mass number {i}' for i in range(6)], 'peir', [str(i) for i in range(6)], _unit(6))
    kb.add(['Is there a liver mass? yes.', 'The spleen is normal.'], 'trainqa', ['a.jpg', 'b.jpg'], _unit(2), _unit(2))
    return kb.finalize(), {'0': ['mass'], '3': ['liver']}


def test_loaded_kb_retrieves_like_the_evaluation_files():
    kb, hl = _kb()
    enc, question = Encoder(), 'Is there a liver mass?'
    expected = rows_with_rag([{'img_id': 'q', 'question': question}], {'q': enc.q_img[0]}, kb, hl,
                             qtxts=enc.q_txt, mode='union')[0]
    with tempfile.TemporaryDirectory() as d:
        save_kb(d, kb, hl)
        got = retrieve(*load_kb(d), enc, Image.new('RGB', (4, 4)), question)
    assert got['caption'] == expected['top_k_captions'][0]
    assert got['highlights'] == expected['highlights']
    assert got['source'] == expected['top_k_sources'][0]
    scores = np.maximum(np.where(kb.has_img, kb.img_mat @ enc.q_img[0], kb.mat @ enc.q_img[0]), kb.mat @ enc.q_txt[0])
    assert abs(got['similarity'] - float(scores.max())) < 1e-6


def test_missing_kb_names_the_build_command():
    with tempfile.TemporaryDirectory() as d:
        with raises(FileNotFoundError, match='demo.kb'):
            load_kb(d)


if __name__ == '__main__':
    run(globals())
