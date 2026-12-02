"""The start-up check on fake /data folders and a fake GPU (CPU). Run: python demo/tests/test_preflight.py"""
import contextlib
import json
import sys
import tempfile
import types
from pathlib import Path

from _util import run

from demo import preflight  # noqa: E402

GIB = 2 ** 30


def _data(root, *, slake=True):
    """A complete /data: adapters, entropy files named after them, a knowledge base."""
    root = Path(root)
    env = {'AIMS_API_TOKEN': 't', 'PHI35_KB': str(root / 'kb')}
    (root / 'kb').mkdir()
    for f in ('kb.npz', 'kb.json'):
        (root / 'kb' / f).write_bytes(b'x')
    for name, adapter in (('VQARAD', 'ad-v'), ('SLAKE', 'ad-s')):
        if name == 'SLAKE' and not slake:
            continue
        folder = root / 'adapters' / adapter
        folder.mkdir(parents=True)
        (folder / 'adapter_config.json').write_text('{}')
        (folder / 'adapter_model.safetensors').write_bytes(b'weights ' + adapter.encode())
        entropy = root / 'entropy' / f'{adapter}.json'
        entropy.parent.mkdir(exist_ok=True)
        entropy.write_text(json.dumps({'adapter': adapter, 'entropy': {str(i): i / 10 for i in range(40)}}))
        env[f'PHI35_ADAPTER_{name}'] = str(folder)
        env[f'PHI35_ENTROPY_{name}'] = str(entropy)
    return env


def _check(env, **kw):
    return preflight.check(env, gpu=False, hash_files=False, **kw)


def test_complete_data_passes():
    with tempfile.TemporaryDirectory() as d:
        r = _check(_data(d))
    assert r.errors == [] and r.warnings == []
    assert any('VQA-RAD' in n and 'τ = 3.800' in n for n in r.notes)
    assert any('SLAKE' in n for n in r.notes)


def test_one_dataset_is_enough():
    with tempfile.TemporaryDirectory() as d:
        r = _check(_data(d, slake=False))
    assert r.errors == [] and not any('SLAKE' in n for n in r.notes)


def test_missing_adapter_weights_are_named():
    with tempfile.TemporaryDirectory() as d:
        env = _data(d)
        (Path(env['PHI35_ADAPTER_SLAKE']) / 'adapter_model.safetensors').unlink()
        r = _check(env)
    assert len(r.errors) == 1 and 'SLAKE' in r.errors[0] and 'adapter_model.safetensors' in r.errors[0]


def test_entropy_file_of_another_adapter_or_absent():
    with tempfile.TemporaryDirectory() as d:
        env = _data(d)
        env['PHI35_ENTROPY_VQARAD'], env['PHI35_ENTROPY_SLAKE'] = env['PHI35_ENTROPY_SLAKE'], env['PHI35_ENTROPY_VQARAD']
        r = _check(env)
        assert len(r.errors) == 2 and all('entropy values are not comparable' in e for e in r.errors)
        env['PHI35_ENTROPY_VQARAD'] = str(Path(d) / 'entropy' / 'gone.json')
        r = _check(env)
        assert any('VQA-RAD' in e and 'gone.json' in e for e in r.errors)


def test_knowledge_base_is_required():
    with tempfile.TemporaryDirectory() as d:
        env = _data(d)
        (Path(env['PHI35_KB']) / 'kb.json').unlink()
        assert 'kb.json' in _check(env).errors[0]
        del env['PHI35_KB']
        assert 'PHI35_KB' in _check(env).errors[0]


def test_nothing_configured_and_open_server():
    r = _check({})
    assert any('데이터셋이 하나도' in e for e in r.errors) and any('AIMS_API_TOKEN' in w for w in r.warnings)


def _fake_manifest(folder, entries):
    real = preflight._release_manifest()
    recorded = entries(real.hash_folder(folder))             # hashed now: the test changes the folder afterwards
    return types.SimpleNamespace(load=lambda: recorded, hash_folder=real.hash_folder)


@contextlib.contextmanager
def _manifest(fake):
    real = preflight._release_manifest
    preflight._release_manifest = lambda: fake
    try:
        yield
    finally:
        preflight._release_manifest = real


def test_adapter_hashes_are_checked_against_the_manifest():
    with tempfile.TemporaryDirectory() as d:
        env = _data(d, slake=False)
        folder = Path(env['PHI35_ADAPTER_VQARAD'])
        fake = _fake_manifest(folder, lambda hashes: {'ad-v': {'files': hashes}})
        with _manifest(fake):
            ok = preflight.check(env, gpu=False)
            assert ok.errors == [] and any('해시 검증 통과' in n for n in ok.notes)
            (folder / 'adapter_model.safetensors').write_bytes(b'tampered')
            bad = preflight.check(env, gpu=False)
            assert len(bad.errors) == 1 and 'adapter_model.safetensors' in bad.errors[0]
        with _manifest(types.SimpleNamespace(load=lambda: {}, hash_folder=fake.hash_folder)):
            unknown = preflight.check(env, gpu=False)
            assert unknown.errors == [] and any('매니페스트에 없어' in w for w in unknown.warnings)


@contextlib.contextmanager
def _gpu(gib, available=True):
    props = types.SimpleNamespace(name='Fake GPU', total_memory=int(gib * GIB))
    cuda = types.SimpleNamespace(is_available=lambda: available, get_device_properties=lambda i: props)
    saved = sys.modules.get('torch')
    sys.modules['torch'] = types.SimpleNamespace(cuda=cuda)
    try:
        yield
    finally:
        if saved is None:
            del sys.modules['torch']
        else:
            sys.modules['torch'] = saved


def test_gpu_memory():
    def gpu_report(env=None):
        r = preflight.Report([], [], [])
        preflight._check_gpu(env or {}, r)
        return r

    with _gpu(22.5):                                         # an L4 reports about 22.5 GiB
        r = gpu_report()
        assert r.errors == [] and 'Fake GPU' in r.notes[0]
    with _gpu(14.6):                                         # a T4
        r = gpu_report()
        assert len(r.errors) == 1 and 'T4' in r.errors[0]
        r = gpu_report({'AIMS_ALLOW_SMALL_GPU': '1'})
        assert r.errors == [] and len(r.warnings) == 1
    with _gpu(0, available=False):
        assert 'GPU 를 찾지 못했습니다' in gpu_report().errors[0]


if __name__ == '__main__':
    run(globals())
