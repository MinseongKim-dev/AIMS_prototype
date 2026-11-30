"""Dataset settings from environment variables (CPU). Run: python demo/tests/test_datasets.py"""
import json
import tempfile
from pathlib import Path

from _util import raises, run

from demo.datasets import Config, configured, resolve  # noqa: E402


def _entropy(d, adapter, scale=10):
    p = Path(d) / f'{adapter}.json'
    p.write_text(json.dumps({'adapter': adapter, 'entropy': {str(i): i / scale for i in range(40)}}),
                 encoding='utf-8')
    return str(p)


def _both(d):
    return {'PHI35_ADAPTER_VQARAD': '/x/a-v', 'PHI35_ENTROPY_VQARAD': _entropy(d, 'a-v'),
            'PHI35_ADAPTER_SLAKE': '/x/a-s/', 'PHI35_ENTROPY_SLAKE': _entropy(d, 'a-s', 100)}


def test_both_datasets_get_their_own_adapter_and_threshold():
    with tempfile.TemporaryDirectory() as d:
        c = configured(_both(d))
        assert list(c) == ['vqarad', 'slake']
        assert c['vqarad'] == ('/x/a-v', 3.8) and c['slake'] == ('/x/a-s/', 0.38)


def test_only_one_dataset():
    with tempfile.TemporaryDirectory() as d:
        env = {k: v for k, v in _both(d).items() if k.endswith('SLAKE')}
        assert list(configured(env)) == ['slake']
        assert resolve(None, configured(env)) == 'slake'


def test_legacy_variables_mean_vqarad():
    c = configured({'PHI35_ADAPTER': '/x/a-v', 'ENTROPY_THRESHOLD': '1.5'})
    assert c == {'vqarad': ('/x/a-v', 1.5)}


def test_specific_variables_win_over_legacy():
    with tempfile.TemporaryDirectory() as d:
        env = {**_both(d), 'PHI35_ADAPTER': '/x/old', 'PHI35_ENTROPY': 'old.json', 'ENTROPY_THRESHOLD': '9'}
        assert configured(env)['vqarad'] == ('/x/a-v', 3.8)


def test_missing_half_names_the_variable():
    with raises(RuntimeError, match='PHI35_ENTROPY_SLAKE'):
        configured({'PHI35_ADAPTER_SLAKE': '/x/a-s'})
    with raises(RuntimeError, match='PHI35_ADAPTER_SLAKE'):
        configured({'PHI35_ENTROPY_SLAKE': 'e.json'})


def test_nothing_configured():
    with raises(RuntimeError, match='PHI35_ADAPTER_VQARAD'):
        configured({})


def test_swapped_entropy_files_are_rejected():
    with tempfile.TemporaryDirectory() as d:
        env = _both(d)
        env['PHI35_ENTROPY_VQARAD'], env['PHI35_ENTROPY_SLAKE'] = (env['PHI35_ENTROPY_SLAKE'],
                                                                   env['PHI35_ENTROPY_VQARAD'])
        with raises(ValueError, match='not comparable'):
            configured(env)


def test_resolve_rejects_unconfigured():
    with raises(ValueError, match='slake'):
        resolve('slake', {'vqarad': Config('a', 1.0)})
    with raises(ValueError):
        resolve('pathvqa', {'vqarad': Config('a', 1.0)})


if __name__ == '__main__':
    run(globals())
