"""Review sheet and its summary. Run: python experiments/query_rewriting/tests/test_review.py"""
import csv
import tempfile
from pathlib import Path

from _fakes import FakeEncoder, small_kb
from _util import raises, run

from experiments.query_rewriting import retrieve as rt  # noqa: E402
from experiments.query_rewriting import review as rv  # noqa: E402
from experiments.query_rewriting import rewrite as rw  # noqa: E402

LEX = rw.load_lexicon()


def build(d, n=40, seed=0):
    rt.run_dataset('vqarad', FakeEncoder(), small_kb(), {}, LEX, d, image_root='/no/images', conditions=('A', 'B'))
    return rv.make_sheet(d, 'vqarad', n, seed)


def read(path):
    with open(path, newline='', encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def fill(path, verdicts):
    rows = read(path)
    for r, v in zip(rows, verdicts):
        r['verdict'] = v
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, rv.COLUMNS)
        w.writeheader()
        w.writerows(rows)


def test_wilson_interval():
    assert rv.wilson(0, 0) is None
    lo, hi = rv.wilson(2, 40)
    assert 0.013 < lo < 0.02 and 0.16 < hi < 0.18                       # 5% of 40: [1.4%, 16.5%]
    assert rv.wilson(0, 30)[0] == 0.0 and rv.wilson(30, 30)[1] == 1.0


def test_sheet_is_a_fixed_seed_sample_of_changed_retrieval_without_answers():
    with tempfile.TemporaryDirectory() as d:
        info = build(d)
        rows = read(info['path'])
        assert len(rows) == info['n_sampled'] == min(40, info['n_pool']) and info['n_pool'] > 40
        assert [r['dataset'] for r in rows] == ['vqarad'] * 40 and all(r['verdict'] == '' for r in rows)
        assert all(r['A_top1_caption'] != r['B_top1_caption'] for r in rows)
        assert 'answer' not in ' '.join(rv.COLUMNS).lower()
        assert [int(r['idx']) for r in rows] == sorted(int(r['idx']) for r in rows)
        again = build(Path(d) / 'again')
        assert [r['idx'] for r in read(again['path'])] == [r['idx'] for r in rows]       # same seed, same sample
        assert [r['idx'] for r in read(build(Path(d) / 'other', seed=1)['path'])] != [r['idx'] for r in rows]


def test_a_small_pool_is_taken_whole():
    with tempfile.TemporaryDirectory() as d:
        info = build(d, n=10000)
        assert info['n_sampled'] == info['n_pool']


def test_summary_counts_verdicts_and_rules():
    with tempfile.TemporaryDirectory() as d:
        path = build(d, n=30)['path']
        fill(path, ['ok'] * 25 + ['distorted'] * 3 + ['Unsure'] * 2)
        s = rv.summarize_sheet(path)
        assert s['counts'] == {'ok': 25, 'distorted': 3, 'unsure': 2} and s['n_reviewed'] == 30
        assert abs(s['distorted_rate'] - 0.1) < 1e-12 and abs(s['distorted_or_unsure_rate'] - 5 / 30) < 1e-12
        assert s['distorted_ci95'][0] < 0.1 < s['distorted_ci95'][1]
        assert sum(v['n'] for v in s['by_rule'].values()) >= 30 and sum(v['distorted'] for v in s['by_rule'].values()) >= 3


def test_incomplete_or_unknown_verdicts_are_refused():
    with tempfile.TemporaryDirectory() as d:
        path = build(d, n=30)['path']
        fill(path, ['ok'] * 20)
        with raises(ValueError, match='10 rows without a verdict'):
            rv.summarize_sheet(path)
        s = rv.summarize_sheet(path, allow_incomplete=True)
        assert s['n_reviewed'] == 20 and s['n_rows'] == 30
        fill(path, ['ok'] * 29 + ['bad?'])
        with raises(ValueError, match='unknown verdicts'):
            rv.summarize_sheet(path)


if __name__ == '__main__':
    run(globals())
