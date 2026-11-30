"""Shared set-up for the plain-script tests (pytest is not required).

Set AIMS_BASEMENT to the team repository before running: python demo/tests/test_pipeline.py
"""
import contextlib
import sys
from pathlib import Path

PROTO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROTO))
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

from demo import _paths  # noqa: E402,F401  (puts the team repository on sys.path)


@contextlib.contextmanager
def raises(*types, match=None):
    try:
        yield
    except types as e:
        if match is not None:
            assert match in str(e), f'{match!r} not in {e}'
        return
    raise AssertionError(f'did not raise {[t.__name__ for t in types]}')


def run(namespace):
    tests = [f for name, f in sorted(namespace.items()) if name.startswith('test_') and callable(f)]
    for f in tests:
        f()
        print('ok', f.__name__)
    print(f'{len(tests)} passed')
