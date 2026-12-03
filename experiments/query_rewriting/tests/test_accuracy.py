"""Accuracy runs and the A/B analysis, on synthetic run files (CPU, no model).
Run: python experiments/query_rewriting/tests/test_accuracy.py"""
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from _fakes import FakeEncoder, small_kb
from _util import raises, run

from experiments.query_rewriting import accuracy as ac  # noqa: E402
from experiments.query_rewriting import retrieve as rt  # noqa: E402
from experiments.query_rewriting import rewrite as rw  # noqa: E402
from phi35cfg.data import load_split  # noqa: E402

ROWS, _ = load_split('vqarad', 'test', check_images=False)
N = len(ROWS)
LEX = rw.load_lexicon()
PRED_NAME = 'vqarad_baseline_test'


def entropy_values():
    return {str(i): ((i * 7919) % N) / N for i in range(N)}      # a permutation: no ties


GATE = ac.gate_ids({int(k): v for k, v in entropy_values().items()}, N, 5.0)


def record(row, prediction, mode, **extra):
    return {'idx': row['idx'], 'question': row['question'], 'answer': row['answer'], 'answer_type': row['answer_type'],
            'prediction': prediction, 'entropy': None, 'mode': mode, 'cfg_applied': mode == 'expert_cfg',
            'highlight_tokens': [], **extra}


def baseline_predictions():
    return [record(r, r['answer'] if r['idx'] % 3 == 0 else 'wrong answer', 'baseline', entropy=0.5) for r in ROWS]


def write_run(path, records, config):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(''.join(json.dumps(r) + '\n' for r in records), encoding='utf-8')
    Path(str(path) + '.meta.json').write_text(json.dumps(config), encoding='utf-8')


def config(condition, **over):
    base = {'mode': 'expert_cfg', 'dataset': 'vqarad', 'top_percent': 5.0, 'adapter': '/a', 'adapter_sha256': 'ad',
            'entropy_sha256': 'en', 'gamma': 1.5, 'cfg': {'gamma': 1.5, 'alpha': 0.01, 'beta': 3.0, 'delta': 3.1},
            'retrieval': f'/x/rag_{condition}.json', 'retrieval_sha256': condition * 8,
            'runtime': {'versions': {'transformers': '4.44.2', 'peft': '0.1', 'torch': '2.4'}, 'gpu': 'L4'}}
    base.update(over)
    return base


def setup(d, better=3, worse=1, mode='expert_cfg', pipeline='cfg5'):
    """Retrieval files + a baseline + an entropy file + A and B runs on the gated questions. B fixes `better`
    wrong answers and breaks `worse` right ones; everything else equals A."""
    d = Path(d)
    rt.run_dataset('vqarad', FakeEncoder(), small_kb(), {}, LEX, d, image_root='/no/images')
    (d / 'baseline.json').write_text(json.dumps(baseline_predictions()), encoding='utf-8')
    (d / 'entropy.json').write_text(json.dumps({'dataset': 'vqarad', 'predictions': PRED_NAME, 'entropy': entropy_values()}))
    gated = GATE if pipeline != 'rag100' else list(range(N))
    a_run = [record(ROWS[i], 'wrong answer' if i % 3 else ROWS[i]['answer'], mode) for i in gated]
    wrong_in_a = [i for i in gated if i % 3][:better]
    right_in_a = [i for i in gated if i % 3 == 0][:worse]
    b_run = []
    for rec in a_run:
        rec = dict(rec)
        if rec['idx'] in wrong_in_a:
            rec['prediction'] = rec['answer']
        elif rec['idx'] in right_in_a:
            rec['prediction'] = 'something else entirely'
        b_run.append(rec)
    return a_run, b_run, wrong_in_a, right_in_a


def args(d, **over):
    base = dict(dataset='vqarad', out_dir=str(d), pipelines=['cfg5'], entropy=str(Path(d) / 'entropy.json'),
                predictions_name=PRED_NAME, top_percent=5.0, data_root=None, baseline=str(Path(d) / 'baseline.json'),
                base_dir='/base', adapter='/adapter', image_root='/images', gamma=None, alpha=None, beta=None,
                delta=None, limit=None, dry_run=True)
    base.update(over)
    return SimpleNamespace(**base)


def put(d, a_run, b_run, pipeline='cfg5', cfg_a=None, cfg_b=None):
    write_run(ac.run_path(d, 'vqarad', pipeline, 'A'), a_run, cfg_a or config('a'))
    write_run(ac.run_path(d, 'vqarad', pipeline, 'B'), b_run, cfg_b or config('b'))


def test_the_gate_selects_23_questions_with_the_highest_entropy():
    assert len(GATE) == 23
    ent = entropy_values()
    assert min(ent[str(i)] for i in GATE) > max(v for k, v in ent.items() if int(k) not in set(GATE))


def test_commands_differ_only_in_retrieval_file_and_output():
    with tempfile.TemporaryDirectory() as d:
        cmds = {(p, c): cmd for p, c, cmd in ac.commands(args(d, pipelines=['cfg5', 'rag5', 'rag100']))}
        assert len(cmds) == 6
        a, b = cmds[('cfg5', 'A')], cmds[('cfg5', 'B')]
        diff = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
        assert [a[i - 1] for i in diff] == ['--retrieval', '--output'] and len(a) == len(b)
        assert a[a.index('--mode') + 1] == 'expert_cfg' and '--gamma' not in a
        rag100 = cmds[('rag100', 'B')]
        assert '--entropy' not in rag100 and '--top-percent' not in rag100 and rag100[rag100.index('--mode') + 1] == 'rag'
        rag5 = cmds[('rag5', 'A')]
        assert rag5[rag5.index('--top-percent') + 1] == '5.0' and '--predictions-name' in rag5 and '--gamma' not in rag5
        assert '--image-root' in a and '--data-root' not in a
        gamma = ac.infer_command(args(d, gamma=1.3), 'cfg5', 'A')
        assert gamma[gamma.index('--gamma') + 1] == '1.3'
        slake = ac.infer_command(args(d, dataset='slake', data_root='/s'), 'rag5', 'B')
        assert '--data-root' in slake and '--image-root' not in slake


def test_run_needs_the_retrieval_files_first():
    with tempfile.TemporaryDirectory() as d:
        with raises(FileNotFoundError, match='run retrieve first'):
            ac.do_run(args(d))
        setup(d)
        ac.do_run(args(d))                                      # dry run: prints only


def test_analysis_counts_gains_and_matches_a_manual_bootstrap():
    with tempfile.TemporaryDirectory() as d:
        a_run, b_run, gained, lost = setup(d, better=3, worse=1)
        put(d, a_run, b_run)
        r = ac.analyze(args(d))
        p = r['pipelines']['cfg5']
        gated = p['comparison']['gated']
        assert r['gate']['n_gated'] == 23 and gated['n'] == 23
        assert (gated['better'], gated['worse'], gated['same']) == (3, 1, 19)
        assert gated['prediction_changed'] == 4
        everything = p['comparison']['all_questions']
        assert (everything['better'], everything['worse'], everything['same']) == (3, 1, N - 4)
        # the difference on all questions, recomputed by hand with the formula of phi35cfg.evaluate.paired_ci
        from common import vqa_scoring as vs
        def merged(run):
            base = {x['idx']: x for x in baseline_predictions()}
            return [{**base, **{x['idx']: x for x in run}}[i] for i in range(N)]
        sa = np.array([vs.score_phi(x) for x in merged(a_run)])
        sb = np.array([vs.score_phi(x) for x in merged(b_run)])
        d_ = sb - sa
        means = d_[np.random.default_rng(0).integers(0, N, (10000, N))].mean(1) * 100
        lo, hi = np.percentile(means, [2.5, 97.5])
        assert abs(everything['diff_pp']['mean'] - d_.mean() * 100) < 1e-9
        assert abs(everything['diff_pp']['ci95'][0] - lo) < 1e-9 and abs(everything['diff_pp']['ci95'][1] - hi) < 1e-9
        assert abs(p['summary']['B']['overall'] - p['summary']['A']['overall'] - everything['diff_pp']['mean']) < 1e-9
        assert (Path(d) / 'accuracy_vqarad.json').is_file()
        assert r['rule'] == 'compliant' and r['controls']['cfg5']['identical_apart_from_retrieval']
        assert r['controls']['cfg5']['retrieval_sha256'] == {'A': 'aaaaaaaa', 'B': 'bbbbbbbb'}


def test_open_and_closed_blocks_partition_the_questions():
    with tempfile.TemporaryDirectory() as d:
        a_run, b_run, _, _ = setup(d)
        put(d, a_run, b_run)
        c = ac.analyze(args(d))['pipelines']['cfg5']['comparison']
        assert c['open']['n'] + c['closed']['n'] == N and c['open']['n'] == 179
        assert c['gated_open']['n'] + c['gated_closed']['n'] == 23
        assert c['open']['better'] + c['closed']['better'] == c['all_questions']['better']


def test_subsets_by_what_the_rewriting_did_are_limited_to_the_gated_questions():
    with tempfile.TemporaryDirectory() as d:
        a_run, b_run, _, _ = setup(d)
        put(d, a_run, b_run)
        r = ac.analyze(args(d))
        c = r['pipelines']['cfg5']['comparison']
        assert {'query_changed', 'top1_caption_changed'} <= set(c) and set(r['subset_sizes']) == {'query_changed', 'top1_caption_changed'}
        pairs = json.loads((Path(d) / 'pairs_vqarad.json').read_text())['pairs']
        expected = [i for i in GATE if pairs[i]['rewritten'] != pairs[i]['original']]
        assert c['query_changed']['n'] == len(expected)
        assert r['subset_sizes']['query_changed'] == sum(p['rewritten'] != p['original'] for p in pairs)
        assert c['query_changed']['n'] <= 23 and c['top1_caption_changed']['n'] <= 23


def test_rag100_runs_cover_all_questions_and_have_no_gate():
    with tempfile.TemporaryDirectory() as d:
        a_run, b_run, _, _ = setup(d, pipeline='rag100', mode='rag')
        put(d, a_run, b_run, 'rag100', config('a', mode='rag'), config('b', mode='rag'))
        r = ac.analyze(args(d, pipelines=['rag100'], entropy=None))
        p = r['pipelines']['rag100']
        assert r['gate'] is None and p['n_gated'] is None and 'gated' not in p['comparison']
        assert p['comparison']['all_questions']['n'] == N


def test_runs_with_another_configuration_are_not_compared():
    with tempfile.TemporaryDirectory() as d:
        a_run, b_run, _, _ = setup(d)
        put(d, a_run, b_run, cfg_b=config('b', adapter_sha256='another'))
        with raises(ValueError, match='adapter_sha256'):
            ac.analyze(args(d))
        put(d, a_run, b_run, cfg_b=config('b', gamma=1.3))
        with raises(ValueError, match='gamma'):
            ac.analyze(args(d))


def test_a_different_environment_is_a_warning_not_an_error():
    with tempfile.TemporaryDirectory() as d:
        a_run, b_run, _, _ = setup(d)
        other = config('b')
        other['runtime'] = {'versions': {'transformers': '5.0.0'}, 'gpu': 'L4'}
        put(d, a_run, b_run, cfg_b=other)
        assert any('different environments' in w for w in ac.analyze(args(d))['warnings'])


def test_a_run_must_hold_exactly_its_target_questions_in_the_right_mode():
    with tempfile.TemporaryDirectory() as d:
        a_run, b_run, _, _ = setup(d)
        put(d, a_run, b_run[:-1])
        with raises(ValueError, match='missing 1'):
            ac.analyze(args(d))
        put(d, a_run, b_run + [record(ROWS[0], 'x', 'expert_cfg')])
        with raises(ValueError, match='unexpected'):
            ac.analyze(args(d))
        put(d, a_run, [dict(r, mode='rag') for r in b_run])
        with raises(ValueError, match="expected mode 'expert_cfg'"):
            ac.analyze(args(d))
        put(d, a_run, b_run)
        wrong = [dict(r) for r in b_run]
        wrong[0]['question'] = 'another question'
        put(d, a_run, wrong)
        with raises(ValueError, match='another question'):
            ac.analyze(args(d))


def test_the_gate_file_must_belong_to_the_baseline_predictions():
    with tempfile.TemporaryDirectory() as d:
        a_run, b_run, _, _ = setup(d)
        put(d, a_run, b_run)
        with raises(ValueError, match='computed on predictions'):
            ac.analyze(args(d, predictions_name='another_baseline'))
        with raises(ValueError, match='--entropy is required'):
            ac.analyze(args(d, entropy=None))


def test_a_run_without_its_meta_file_is_refused():
    with tempfile.TemporaryDirectory() as d:
        a_run, b_run, _, _ = setup(d)
        put(d, a_run, b_run)
        Path(str(ac.run_path(d, 'vqarad', 'cfg5', 'B')) + '.meta.json').unlink()
        with raises(ValueError, match='no .meta.json'):
            ac.analyze(args(d))


def test_summary_prints():
    with tempfile.TemporaryDirectory() as d:
        a_run, b_run, _, _ = setup(d)
        put(d, a_run, b_run)
        ac.print_summary(ac.analyze(args(d)))


if __name__ == '__main__':
    run(globals())
