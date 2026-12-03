"""Retrieval conditions A / B / TA / TB with a fake encoder and a small KB (CPU).
Run: python experiments/query_rewriting/tests/test_retrieve.py"""
import json
import tempfile
from pathlib import Path

import numpy as np
from _fakes import FakeEncoder, small_kb, vec
from _util import raises, run

from experiments.query_rewriting import retrieve as rt  # noqa: E402
from experiments.query_rewriting import rewrite as rw  # noqa: E402
from experiments.query_rewriting.qrdata import test_rows as dataset_rows  # noqa: E402

LEX = rw.load_lexicon()
ROWS = dataset_rows('vqarad')
PAIRS = rw.make_pairs([r['question'] for r in ROWS], LEX)
CHANGED = [i for i, p in enumerate(PAIRS) if p['rewritten'] != p['original']]
# an open question whose rewritten query will find a planted caption that holds its answer
TARGET = next(i for i in CHANGED if ROWS[i]['answer_type'] == 'OPEN' and len(ROWS[i]['answer'].strip()) >= 4)
PLANTED_CAPTION = f'planted caption: {ROWS[TARGET]["answer"]}'
KB = small_kb({PLANTED_CAPTION: PAIRS[TARGET]['rewritten']})


def _run(d, **kw):
    return rt.run_dataset('vqarad', FakeEncoder(), KB, {}, LEX, d, image_root='/no/images', **kw)


def test_union_ranking_equals_the_teams_retrieve():
    enc = FakeEncoder()
    for i in range(0, 400, 37):
        q = enc.images([f'x{i}.jpg'])[0]
        t = enc.text([ROWS[i]['question']])[0]
        assert list(KB.retrieve(q, 5, qtxt=t, mode='union')) == list(np.argsort(rt.union_scores(KB, q, t))[::-1][:5])


def test_text_arm_ranks_by_question_text_only():
    enc = FakeEncoder()
    skb = rt.ScoredKB(KB)
    q, t = enc.images(['a.jpg'])[0], enc.text(['Is the heart enlarged?'])[0]
    top = skb.retrieve(q, 5, qtxt=t, mode='text')
    assert list(top) == list(np.argsort(KB.mat @ t)[::-1][:5])
    assert np.allclose(skb.log[0][1], (KB.mat @ t)[top])
    other = skb.retrieve(enc.images(['zzz.jpg'])[0], 5, qtxt=t, mode='text')
    assert list(other) == list(top)                                            # the image plays no role


def test_a_question_that_was_not_rewritten_keeps_the_same_vector():
    original, rewritten = rt.query_text_features(FakeEncoder(), PAIRS)
    same = [i for i in range(len(PAIRS)) if i not in set(CHANGED)]
    assert np.array_equal(original[same], rewritten[same])
    assert not np.array_equal(original[CHANGED], rewritten[CHANGED])


def test_four_conditions_in_team_format_and_b_differs_only_where_the_query_changed():
    with tempfile.TemporaryDirectory() as d:
        s = _run(d)
        assert s['n'] == 451 and s['n_query_changed'] == len(CHANGED) and set(s['files']) == {'A', 'B', 'TA', 'TB'}
        files = {c: json.loads((Path(d) / f'rag_vqarad_peir_roco_trainqa_v2_{c}.json').read_text()) for c in 'A B TA TB'.split()}
        detail = json.loads((Path(d) / 'retrieval_vqarad.json').read_text())
        for c, rows in files.items():
            assert len(rows) == 451
            assert all({'top_k_captions', 'top_k_sources', 'highlights', 'top1_same_image', 'retrieval_query'} <= set(r) for r in rows)
            assert [r['question'] for r in rows] == [r['question'] for r in ROWS]          # the model input stays the original
        assert all(r['retrieval_query'] == r['question'] for r in files['A'])
        assert all(files['B'][i]['retrieval_query'] == PAIRS[i]['rewritten'] for i in range(451))
        # B can differ from A only for rewritten questions: everything else is byte-identical
        unchanged = [i for i in range(451) if i not in set(CHANGED)]
        for i in unchanged:
            assert files['B'][i]['top_k_captions'] == files['A'][i]['top_k_captions']
            assert detail['conditions']['B']['scores'][i] == detail['conditions']['A']['scores'][i]
            assert files['TB'][i]['top_k_captions'] == files['TA'][i]['top_k_captions']
        # the planted caption: only the rewritten query finds it
        assert files['B'][TARGET]['top_k_captions'][0] == PLANTED_CAPTION
        assert files['A'][TARGET]['top_k_captions'][0] != PLANTED_CAPTION
        assert files['TB'][TARGET]['top_k_captions'][0] == PLANTED_CAPTION
        assert detail['conditions']['B']['scores'][TARGET][0] > 0.999


def test_the_written_files_load_with_the_real_phi35cfg_loader():
    from phi35cfg import data, retrieval
    rows, _ = data.load_split('vqarad', 'test', check_images=False)
    with tempfile.TemporaryDirectory() as d:
        _run(d, conditions=('A', 'B'))
        for cond in ('A', 'B'):
            loaded = retrieval.load_retrieval(Path(d) / f'rag_vqarad_peir_roco_trainqa_v2_{cond}.json', rows)
            assert len(loaded) == 451 and all('reference' in x and 'file_highlights' in x for x in loaded)
            if cond == 'B':
                assert loaded[TARGET]['reference'] == PLANTED_CAPTION


def test_a_rewritten_question_in_the_question_field_would_be_refused_by_the_loader():
    from phi35cfg import data, retrieval
    rows, _ = data.load_split('vqarad', 'test', check_images=False)
    with tempfile.TemporaryDirectory() as d:
        _run(d, conditions=('A',))
        path = Path(d) / 'rag_vqarad_peir_roco_trainqa_v2_A.json'
        recs = json.loads(path.read_text())
        recs[TARGET]['question'] = PAIRS[TARGET]['rewritten']
        path.write_text(json.dumps(recs))
        with raises(ValueError, match='another question'):
            retrieval.load_retrieval(path, rows)


def test_parity_with_a_released_file_is_a_gate():
    with tempfile.TemporaryDirectory() as d:
        _run(d, conditions=('A',))
        a_file = Path(d) / 'rag_vqarad_peir_roco_trainqa_v2_A.json'
        s = _run(Path(d) / 'again', conditions=('A',), released=a_file)
        assert s['parity']['top1_caption_rate'] == 1.0 and s['parity']['highlights_same'] == 451
        assert (Path(d) / 'again' / 'parity_vqarad.json').is_file()
        recs = json.loads(a_file.read_text())
        for r in recs[:60]:
            r['top_k_captions'] = ['something else'] + r['top_k_captions'][1:]
        bad = Path(d) / 'doctored.json'
        bad.write_text(json.dumps(recs))
        with raises(RuntimeError, match='Stop'):
            _run(Path(d) / 'third', conditions=('A',), released=bad)
        recs[0]['question'] = 'another question'
        bad.write_text(json.dumps(recs))
        with raises(ValueError, match='another question'):
            _run(Path(d) / 'fourth', conditions=('A',), released=bad)


def test_a_trial_run_with_limit():
    with tempfile.TemporaryDirectory() as d:
        s = _run(d, conditions=('A', 'B'), limit=12)
        assert s['n'] == 12 and s['limit'] == 12
        assert len(json.loads((Path(d) / 'rag_vqarad_peir_roco_trainqa_v2_B.json').read_text())) == 12


def test_a_trial_run_is_checked_against_the_same_first_rows_of_the_released_file():
    with tempfile.TemporaryDirectory() as d:
        _run(d, conditions=('A',))
        released = Path(d) / 'rag_vqarad_peir_roco_trainqa_v2_A.json'            # the full 451 rows
        s = _run(Path(d) / 'trial', conditions=('A',), limit=5, released=released)
        assert s['n'] == 5 and s['parity']['n'] == 5 and s['parity']['top1_caption_rate'] == 1.0
        recs = json.loads(released.read_text())
        recs[2]['question'] = 'another question'
        released.write_text(json.dumps(recs))
        with raises(ValueError, match='another question'):
            _run(Path(d) / 'trial2', conditions=('A',), limit=5, released=released)


if __name__ == '__main__':
    run(globals())
