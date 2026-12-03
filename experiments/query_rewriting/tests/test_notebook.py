"""The Colab notebook: valid JSON, valid Python, and every command in it is accepted by the real argument parsers.
Run: python experiments/query_rewriting/tests/test_notebook.py"""
import argparse
import importlib
import json
import re
import shlex
from pathlib import Path

from _util import run

NOTEBOOK = Path(__file__).resolve().parents[1] / 'Query_Rewriting_Experiment.ipynb'
VALUES = {'images': '--image-root /img', 'LOCAL[ds]': '/adapter', 'ds': 'vqarad'}


class Parsed(Exception):
    pass


def cells():
    return json.loads(NOTEBOOK.read_text(encoding='utf-8'))['cells']


def code_sources():
    return [''.join(c['source']).replace('\\\n', ' ') for c in cells() if c['cell_type'] == 'code']


def commands():
    out = []
    for src in code_sources():
        for line in src.splitlines():
            line = line.strip()
            if line.startswith('!python -m experiments.query_rewriting.'):
                line = re.sub(r'\{([^}]*)\}', lambda m: VALUES.get(m.group(1), '/x'), line[1:])
                out.append(shlex.split(line))
    return out


def test_notebook_is_valid_and_its_python_compiles():
    nb = json.loads(NOTEBOOK.read_text(encoding='utf-8'))
    assert nb['nbformat'] == 4 and len(nb['cells']) >= 15
    for src in code_sources():
        lines = [l[:len(l) - len(l.lstrip())] + 'pass' if l.lstrip().startswith(('!', '%')) else l for l in src.splitlines()]
        compile('\n'.join(lines), 'cell', 'exec')


def test_every_command_is_accepted_by_its_parser():
    original = argparse.ArgumentParser.parse_args

    def parse_only(self, args=None, namespace=None):
        original(self, args, namespace)
        raise Parsed()

    cmds = commands()
    assert len(cmds) >= 12
    seen = set()
    argparse.ArgumentParser.parse_args = parse_only
    try:
        for argv in cmds:
            module = importlib.import_module(argv[2])
            seen.add(argv[2].rsplit('.', 1)[1])
            try:
                module.main(argv[3:])
            except Parsed:
                pass
    finally:
        argparse.ArgumentParser.parse_args = original
    assert seen == {'scan', 'rewrite', 'retrieve', 'metrics', 'review', 'accuracy', 'table4'}


def test_the_notebook_follows_the_experiments_rules():
    text = ' '.join(code_sources())
    assert '_gt' not in text and 'expert_rag_gt' not in text                  # relaxed rows are excluded
    assert 'AIMS_shared' in ' '.join(''.join(c['source']) for c in cells())
    assert f'{{OUT}}/trial' in text and '--limit 5' in text                    # a trial run goes to its own folder
    assert text.count('--allow-draft') >= 2                                    # the full run is the one without it
    full = next(l for l in text.split('!python') if 'retrieve' in l and '--limit' not in l)
    assert '--allow-draft' not in full


if __name__ == '__main__':
    run(globals())
