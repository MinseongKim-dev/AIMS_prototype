"""Retrieval metrics on the output of retrieve.py (fake encoder, small KB).
Run: python experiments/query_rewriting/tests/test_metrics.py"""
import json
import tempfile
from pathlib import Path

from _fakes import FakeEncoder, small_kb
from _util import run

from experiments.query_rewriting import metrics as mt  # noqa: E402
from experiments.query_rewriting import retrieve as rt  # noqa: E402
from experiments.query_rewriting import rewrite as rw  # noqa: E402
from experiments.query_rewriting.qrdata import test_rows as dataset_rows  # noqa: E402

LEX = rw.load_lexicon()
ROWS = dataset_rows('vqarad')
PAIRS = rw.make_pairs([r['question'] for r in ROWS], LEX)
CHANGED = [i for i, p in enumerate(PAIRS) if p['rewritten'] != p['original']]
TARGET = next(i for i in CHANGED if ROWS[i]['answer_type'] == 'OPEN' and len(ROWS[i]['answer'].strip()) >= 4)
KB = small_kb({f'planted caption: {ROWS[TARGET]["answer"]}': PAIRS[TARGET]['rewritten']})


def _analyze(d):
    rt.run_dataset('vqarad', FakeEncoder(), KB, {}, LEX, d, image_root='/no/images')
    return mt.analyze(d, 'vqarad')


def test_answer_matching_is_by_whole_words_after_normalizing():
    assert mt.answer_in_caption('Liver', 'A CT of the LIVER, axial.')
    assert not mt.answer_in_caption('lung', 'pulmonary lungs')           # 'lungs' is another word
    assert mt.answer_in_caption('left lower lobe', 'Opacity in the left lower lobe.')
    assert not mt.answer_in_caption('', 'anything')
    assert mt.answer_in_caption('t2', 'T2-weighted image')               # punctuation splits words


def test_hit_flags_are_none_for_closed_questions():
    rows = [{'answer_type': 'CLOSED', 'answer': 'yes', 'top_k_captions': ['yes']},
            {'answer_type': 'OPEN', 'answer': 'liver', 'top_k_captions': ['x', 'the liver']}]
    assert mt.hit_flags(rows, 1) == [None, False]
    assert mt.hit_flags(rows, 2) == [None, True]


def test_paired_bootstrap_is_deterministic_and_handles_no_pairs():
    a, b = [1, 1, 0, 1, 0, 0] * 5, [0, 1, 0, 0, 0, 1] * 5
    r1, r2 = mt.paired_bootstrap(a, b, scale=100), mt.paired_bootstrap(a, b, scale=100)
    assert r1 == r2 and r1['n'] == 30
    assert abs(r1['mean'] - 100 * (sum(a) - sum(b)) / 30) < 1e-9
    assert r1['ci95'][0] <= r1['mean'] <= r1['ci95'][1]
    assert mt.paired_bootstrap([], []) is None
    zero = mt.paired_bootstrap([1, 0, 1], [1, 0, 1])
    assert zero['mean'] == 0 and zero['ci95'] == [0.0, 0.0]


def test_analysis_finds_the_planted_gain_only_in_the_rewritten_subset():
    with tempfile.TemporaryDirectory() as d:
        r = _analyze(d)
        assert r['n'] == 451 and r['n_query_changed'] == len(CHANGED)
        assert r['n_open'] + r['n_closed'] == 451
        assert (Path(d) / 'metrics_vqarad.json').is_file()
        cmp = r['comparisons']['B_vs_A']
        sub, allq = cmp['rewritten_query_subset'], cmp['all_questions']
        assert sub['n'] == len(CHANGED) and allq['n'] == 451
        # a fake encoder gives every rewritten text an unrelated vector, so many top-1s move; none outside the subset
        assert sub['top1_changed'] == allq['top1_changed'] >= 1
        assert sub['top1_changed'] <= len(CHANGED)
        assert sub['hit_top1_open']['gained'] == 1 and sub['hit_top1_open']['lost'] == 0
        assert allq['hit_top1_open']['gained'] == 1
        assert allq['hit_top1_open']['diff_pp']['mean'] > 0
        assert abs(allq['top1_change_rate'] - allq['top1_changed'] / 451) < 1e-12
        assert abs(sub['top1_change_rate'] - sub['top1_changed'] / len(CHANGED)) < 1e-12
        assert sub['hit_top1_open']['diff_pp']['n'] == sum(ROWS[i]['answer_type'] == 'OPEN' for i in CHANGED)


def test_unrewritten_questions_cannot_differ_between_a_and_b():
    with tempfile.TemporaryDirectory() as d:
        r = _analyze(d)
        a, b = r['conditions']['A'], r['conditions']['B']
        assert a['mode'] == b['mode'] == 'union' and a['query'] == 'original' and b['query'] == 'rewritten'
        assert b['hit_top1_open']['hits'] == a['hit_top1_open']['hits'] + 1
        assert a['same_image_top1']['all']['n'] == 451
        assert set(r['comparisons']) == {'B_vs_A', 'TB_vs_TA'}


def test_text_arm_is_reported_separately_and_conditions_may_be_missing():
    with tempfile.TemporaryDirectory() as d:
        rt.run_dataset('vqarad', FakeEncoder(), KB, {}, LEX, d, image_root='/no/images', conditions=('A', 'B'))
        r = mt.analyze(d, 'vqarad')
        assert set(r['conditions']) == {'A', 'B'} and set(r['comparisons']) == {'B_vs_A'}


def test_similarity_difference_matches_a_manual_computation():
    with tempfile.TemporaryDirectory() as d:
        r = _analyze(d)
        detail = json.loads((Path(d) / 'retrieval_vqarad.json').read_text())['conditions']
        manual = sum(detail['B']['scores'][i][0] - detail['A']['scores'][i][0] for i in CHANGED) / len(CHANGED)
        sim = r['comparisons']['B_vs_A']['rewritten_query_subset']['similarity_top1']['mean_diff']
        assert sim['n'] == len(CHANGED) and abs(sim['mean'] - manual) < 1e-9
        assert detail['B']['scores'][TARGET][0] > 0.999


def test_summary_prints_without_error(capsys=None):
    with tempfile.TemporaryDirectory() as d:
        mt.print_summary(_analyze(d))


if __name__ == '__main__':
    run(globals())
