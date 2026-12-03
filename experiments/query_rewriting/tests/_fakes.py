"""A tiny stand-in for BiomedCLIP and a small knowledge base, for CPU tests."""
import hashlib
import os

import numpy as np

D = 16


def vec(key):
    seed = int(hashlib.sha256(key.encode('utf-8')).hexdigest()[:8], 16)
    v = np.random.default_rng(seed).normal(size=D)
    return (v / np.linalg.norm(v)).astype(np.float32)


class FakeEncoder:
    """Deterministic unit vectors: the same text (image file name) always gives the same vector."""

    def text(self, texts, bs=256):
        return np.stack([vec('t:' + t) for t in texts])

    def images(self, paths, bs=32):
        return np.stack([vec('i:' + os.path.basename(p)) for p in paths])


def small_kb(planted=None):
    """A KB of 20 PEIR, 20 ROCO and 6 trainqa entries. `planted`: {caption: query text whose embedding it gets}."""
    from common.build_rag_testjson import KB
    kb = KB()
    kb.add([f'peir caption {i}' for i in range(20)], 'peir', [str(i) for i in range(20)],
           np.stack([vec(f'kb-peir-{i}') for i in range(20)]))
    kb.add([f'roco caption {i}' for i in range(20)], 'roco', [None] * 20, np.stack([vec(f'kb-roco-{i}') for i in range(20)]))
    names = [f'synpic{i}.jpg' for i in range(6)]
    kb.add([f'trainqa {i}? yes. is it normal? liver.' for i in range(6)], 'trainqa', names,
           np.stack([vec(f'kb-qa-{i}') for i in range(6)]), np.stack([vec('i:' + n) for n in names]))
    if planted:
        kb.add(list(planted), 'roco', [None] * len(planted), np.stack([vec('t:' + q) for q in planted.values()]))
    return kb.finalize()
