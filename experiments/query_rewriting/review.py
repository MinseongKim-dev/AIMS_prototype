"""Manual review of the rewritten questions (design step 4, section 4.3: does the rewriting distort the meaning?).

  python -m experiments.query_rewriting.review sheet   --out-dir OUT --dataset vqarad [--n 40] [--seed 0]
  python -m experiments.query_rewriting.review summary --sheet OUT/review_vqarad.csv

`sheet` draws a fixed-seed sample of the questions whose top-1 caption changed between A and B (all of them when there
are fewer than --n; the questions whose query changed but whose caption did not are not sampled) and writes a CSV with
the original question, the rewritten one, the rules that fired and both top-1 captions. The answer and every accuracy
number are left out, so the reviewer judges the wording only. The reviewer fills `verdict`:
  ok         every added phrase is a correct full name / synonym for what the question says
  distorted  an added phrase is wrong, ambiguous in this context, or points to another finding / organ / modality
  unsure     cannot be decided from the question
`summary` counts the verdicts and gives the Wilson 95% interval of the distorted rate.
"""
import argparse
import csv
import json
import math
import random
from pathlib import Path
from typing import List, Optional

from .qrdata import DATASETS
from .accuracy import retrieval_path

VERDICTS = ('ok', 'distorted', 'unsure')
COLUMNS = ['dataset', 'idx', 'original', 'rewritten', 'rules', 'A_top1_caption', 'B_top1_caption',
           'A_top1_source', 'B_top1_source', 'verdict', 'note']


def wilson(k, n, z=1.959964):
    """95% Wilson score interval of a proportion; None for n = 0."""
    if n == 0:
        return None
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [max(0.0, centre - half), min(1.0, centre + half)]


def make_sheet(out_dir, dataset, n=40, seed=0):
    out_dir = Path(out_dir)
    pairs = json.loads((out_dir / f'pairs_{dataset}.json').read_text(encoding='utf-8'))['pairs']
    a, b = (json.loads(retrieval_path(out_dir, dataset, c).read_text(encoding='utf-8')) for c in ('A', 'B'))
    if not len(pairs) == len(a) == len(b):
        raise ValueError(f'{dataset}: {len(pairs)} pairs, {len(a)} A rows, {len(b)} B rows')
    pool = [i for i in range(len(pairs)) if a[i]['top_k_captions'][0] != b[i]['top_k_captions'][0]]
    chosen = sorted(random.Random(seed).sample(pool, min(n, len(pool))))
    rows = [{'dataset': dataset, 'idx': i, 'original': pairs[i]['original'], 'rewritten': pairs[i]['rewritten'],
             'rules': '; '.join(f'{x["kind"]}: {x["term"]} -> {x["added"]}' for x in pairs[i]['applied']),
             'A_top1_caption': a[i]['top_k_captions'][0], 'B_top1_caption': b[i]['top_k_captions'][0],
             'A_top1_source': a[i]['top_k_sources'][0], 'B_top1_source': b[i]['top_k_sources'][0],
             'verdict': '', 'note': ''} for i in chosen]
    path = out_dir / f'review_{dataset}.csv'
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return {'path': str(path), 'n_pool': len(pool), 'n_sampled': len(rows), 'seed': seed}


def summarize_sheet(path, allow_incomplete=False):
    with open(path, newline='', encoding='utf-8-sig') as f:
        rows = list(csv.DictReader(f))
    verdicts = [r['verdict'].strip().lower() for r in rows]
    bad = sorted({v for v in verdicts if v and v not in VERDICTS})
    if bad:
        raise ValueError(f'{Path(path).name}: unknown verdicts {bad}; use {VERDICTS}')
    blank = [r['idx'] for r, v in zip(rows, verdicts) if not v]
    if blank and not allow_incomplete:
        raise ValueError(f'{Path(path).name}: {len(blank)} rows without a verdict (idx {blank[:8]}...)')
    done = [v for v in verdicts if v]
    n = len(done)
    counts = {v: done.count(v) for v in VERDICTS}
    return {'sheet': Path(path).name, 'n_rows': len(rows), 'n_reviewed': n, 'counts': counts,
            'distorted_rate': counts['distorted'] / n if n else None, 'distorted_ci95': wilson(counts['distorted'], n),
            'distorted_or_unsure_rate': (counts['distorted'] + counts['unsure']) / n if n else None,
            'by_rule': _by_rule(rows, verdicts)}


def _by_rule(rows, verdicts):
    out = {}
    for r, v in zip(rows, verdicts):
        if not v:
            continue
        for kind in {x.split(':')[0] for x in r['rules'].split('; ') if x}:
            slot = out.setdefault(kind, {'n': 0, 'distorted': 0})
            slot['n'] += 1
            slot['distorted'] += v == 'distorted'
    return out


def main(argv: Optional[List[str]] = None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='command', required=True)
    s = sub.add_parser('sheet')
    s.add_argument('--out-dir', required=True)
    s.add_argument('--dataset', choices=DATASETS, required=True)
    s.add_argument('--n', type=int, default=40, help='30-50 in the design')
    s.add_argument('--seed', type=int, default=0)
    m = sub.add_parser('summary')
    m.add_argument('--sheet', required=True)
    m.add_argument('--allow-incomplete', action='store_true')
    m.add_argument('--out')
    a = p.parse_args(argv)
    if a.command == 'sheet':
        r = make_sheet(a.out_dir, a.dataset, a.n, a.seed)
        print(f'{r["n_sampled"]} of {r["n_pool"]} questions with a changed top-1 caption written to {r["path"]}; fill `verdict`')
    else:
        r = summarize_sheet(a.sheet, a.allow_incomplete)
        ci = r['distorted_ci95']
        print(f'{r["n_reviewed"]}/{r["n_rows"]} reviewed: {r["counts"]}; distorted '
              + (f'{r["distorted_rate"]:.1%} [{ci[0]:.1%}, {ci[1]:.1%}]' if ci else '-'))
        if a.out:
            Path(a.out).write_text(json.dumps(r, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()
