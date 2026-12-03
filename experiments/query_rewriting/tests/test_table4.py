"""Table 4 assembled from the files of the other stages. Run: python experiments/query_rewriting/tests/test_table4.py"""
import csv
import json
import tempfile
from pathlib import Path

from _fakes import FakeEncoder, small_kb
from _util import raises, run
from test_accuracy import LEX, N, PRED_NAME, args, put, setup  # noqa: E402

from experiments.query_rewriting import accuracy as ac  # noqa: E402
from experiments.query_rewriting import metrics as mt  # noqa: E402
from experiments.query_rewriting import review as rv  # noqa: E402
from experiments.query_rewriting import table4 as t4  # noqa: E402


def full(d, reviewed=True):
    a_run, b_run, _, _ = setup(d)                       # also writes the retrieval files and pairs
    mt.analyze(d, 'vqarad')
    put(d, a_run, b_run)
    ac.analyze(args(d))
    if reviewed:
        path = rv.make_sheet(d, 'vqarad', 30)['path']
        text = Path(path).read_text(encoding='utf-8-sig')
        rows = list(csv.DictReader(text.splitlines()))
        for i, r in enumerate(rows):
            r['verdict'] = 'distorted' if i < 2 else 'ok'
        with open(path, 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.DictWriter(f, rv.COLUMNS)
            w.writeheader()
            w.writerows(rows)
        Path(d, 'review_summary_vqarad.json').write_text(json.dumps(rv.summarize_sheet(path)))


def test_the_table_has_all_sections_and_the_numbers_of_the_files():
    with tempfile.TemporaryDirectory() as d:
        full(d)
        text = t4.write_table(d, ['vqarad'])
        for heading in ('## A. Retrieval', '## B. VQA accuracy', '## C. Side effects', '## D. Supplementary'):
            assert heading in text
        m = json.loads(Path(d, 'metrics_vqarad.json').read_text())
        acc = json.loads(Path(d, 'accuracy_vqarad.json').read_text())
        assert f'{m["n_query_changed"]}/451' in text and '0 |' in text                       # API calls
        assert 'ExpertCFG-5' in text and 'gated questions (n=23)' in text
        overall = acc['pipelines']['cfg5']['comparison']['all_questions']['diff_pp']
        assert f'{overall["mean"]:+.2f} [{overall["ci95"][0]:+.2f}, {overall["ci95"][1]:+.2f}]' in text
        assert '2/30 (6.7%' in text                                                           # review: 2 of 30 distorted
        assert Path(d, 'table4.md').is_file() and Path(d, 'table4.csv').is_file()
        rows = list(csv.reader(open(Path(d, 'table4.csv'), encoding='utf-8-sig')))
        assert rows[0][:3] == ['section', 'dataset', 'row'] and {r[0] for r in rows[1:]} >= {'retrieval', 'accuracy', 'side_effects', 'text_only'}


def test_missing_parts_are_left_out_and_not_invented():
    with tempfile.TemporaryDirectory() as d:
        full(d, reviewed=False)
        Path(d, 'accuracy_vqarad.json').unlink()
        text = t4.build_table(d, ['vqarad'])[0]
        assert 'not reviewed yet' in text and 'ExpertCFG-5' not in text
        Path(d, 'metrics_vqarad.json').unlink()
        with raises(FileNotFoundError, match='no metrics'):
            t4.build_table(d, ['vqarad'])


def test_formatting_helpers():
    assert t4.diff_text({'mean': 0.5, 'ci95': [-1.0, 2.0]}) == '+0.50 [-1.00, +2.00]' and t4.diff_text(None) == '–'
    assert t4.pct(0.1234) == '12.3' and t4.pct(None) == '–'


if __name__ == '__main__':
    run(globals())
