"""Retrieval metrics of the query rewriting experiment (design step 4, section 4.1).

  python -m experiments.query_rewriting.metrics --out-dir OUT [--datasets vqarad slake]

Reads what retrieve.py wrote and writes metrics_<dataset>.json. Definitions (they are also stored in the file):
  Top-1 / Top-5 Hit (open questions only)   the normalized answer occurs, as whole words, in the top-1 (any of the top-5)
                                            retrieved caption. Closed (yes/no) questions have no hit: the answer is a common word.
  same-image top-1                          the top-1 entry is the training QA of the very image being asked about
                                            (a leak-like shortcut that VQA-RAD has: 189 of 203 test images are also in train)
  top-1 change rate                         share of questions whose top-1 entry differs from condition A
  similarity                                the retrieval score of the top-1 entry under each condition's own query
Differences (B - A) come with 95% bootstrap intervals over question pairs (10,000 resamples, seed 0, the formula of
phi35cfg.evaluate.paired_ci). Every number is also given for the questions whose query was actually rewritten.
"""
import argparse
import json
import re
import statistics
from pathlib import Path
from typing import List, Optional

import numpy as np

from .qrdata import DATASETS, LABELS
from .retrieve import CONDITIONS, SUFFIX

N_BOOT = 10000
SEED = 0
PAIRS = (('B', 'A'), ('TB', 'TA'))       # (treatment, control)
DEFINITIONS = {
    'hit': 'open questions only: the normalized answer occurs as whole words in the top-1 (top-5) retrieved caption',
    'same_image_top1': 'top-1 entry is the training QA of the same image',
    'similarity': 'retrieval score of the top-1 entry under the condition\'s own query',
    'ci': '95% paired bootstrap, 10000 resamples, seed 0',
}


def normalize(text):
    return ' '.join(re.findall(r'[a-z0-9]+', str(text).lower()))


def answer_in_caption(answer, caption):
    a = normalize(answer)
    if not a:
        return False
    return re.search(r'(?<![a-z0-9])' + re.escape(a) + r'(?![a-z0-9])', normalize(caption)) is not None


def hit_flags(rows, k):
    """One entry per question: True / False for open questions, None for closed ones."""
    return [None if r['answer_type'] != 'OPEN' else any(answer_in_caption(r['answer'], c) for c in r['top_k_captions'][:k])
            for r in rows]


def paired_bootstrap(new, ref, scale=1.0, n=N_BOOT, seed=SEED):
    """Mean of (new - ref) * scale with its 95% bootstrap interval; None when there are no pairs."""
    d = np.asarray(new, dtype=float) - np.asarray(ref, dtype=float)
    if len(d) == 0:
        return None
    rng = np.random.default_rng(seed)
    means = d[rng.integers(0, len(d), (n, len(d)))].mean(1) * scale
    lo, hi = np.percentile(means, [2.5, 97.5])
    return {'mean': float(d.mean() * scale), 'ci95': [float(lo), float(hi)], 'n': int(len(d))}


def _rate(flags):
    flags = [f for f in flags if f is not None]
    return {'hits': int(sum(flags)), 'n': len(flags), 'rate': sum(flags) / len(flags) if flags else None}


def condition_metrics(rows, scores):
    open_, closed = [r['answer_type'] == 'OPEN' for r in rows], [r['answer_type'] == 'CLOSED' for r in rows]
    same = [bool(r['top1_same_image']) for r in rows]
    sources = {}
    for r in rows:
        sources[r['top_k_sources'][0]] = sources.get(r['top_k_sources'][0], 0) + 1
    sim = [s[0] for s in scores]
    return {
        'hit_top1_open': _rate(hit_flags(rows, 1)),
        'hit_top5_open': _rate(hit_flags(rows, 5)),
        'same_image_top1': {'all': _rate(same), 'open': _rate([s for s, o in zip(same, open_) if o]),
                            'closed': _rate([s for s, c in zip(same, closed) if c])},
        'top1_source_share': {k: v / len(rows) for k, v in sorted(sources.items())},
        'similarity_top1': {'mean': statistics.fmean(sim), 'median': statistics.median(sim)},
    }


def compare(treat, control, changed_query):
    """treat / control: {'rows', 'top', 'scores'}. Everything for all questions and for the rewritten-query subset."""
    n = len(control['rows'])
    everything, subset = list(range(n)), [i for i in range(n) if changed_query[i]]

    def block(idx):
        if not idx:
            return {'n': 0}
        pick = lambda xs: [xs[i] for i in idx]
        rt, rc = pick(treat['rows']), pick(control['rows'])
        tt, tc = pick(treat['top']), pick(control['top'])
        out = {'n': len(idx),
               'top1_changed': int(sum(a[0] != b[0] for a, b in zip(tt, tc))),
               'top1_caption_changed': int(sum(a['top_k_captions'][0] != b['top_k_captions'][0] for a, b in zip(rt, rc))),
               'top5_overlap_mean': statistics.fmean(len(set(a) & set(b)) / len(set(a) | set(b)) for a, b in zip(tt, tc))}
        out['top1_change_rate'] = out['top1_changed'] / len(idx)
        for name, k in (('hit_top1_open', 1), ('hit_top5_open', 5)):
            ft, fc = hit_flags(rt, k), hit_flags(rc, k)
            pairs = [(a, b) for a, b in zip(ft, fc) if a is not None]
            out[name] = {'gained': sum(a and not b for a, b in pairs), 'lost': sum(b and not a for a, b in pairs),
                         'diff_pp': paired_bootstrap([a for a, _ in pairs], [b for _, b in pairs], scale=100)}
        out['same_image_top1'] = {
            'gained': int(sum(a['top1_same_image'] and not b['top1_same_image'] for a, b in zip(rt, rc))),
            'lost': int(sum(b['top1_same_image'] and not a['top1_same_image'] for a, b in zip(rt, rc))),
            'diff_pp': paired_bootstrap([a['top1_same_image'] for a in rt], [b['top1_same_image'] for b in rc], scale=100)}
        st, sc = [s[0] for s in pick(treat['scores'])], [s[0] for s in pick(control['scores'])]
        out['similarity_top1'] = {'mean_diff': paired_bootstrap(st, sc),
                                  'median_diff': statistics.median(st) - statistics.median(sc)}
        return out

    return {'all_questions': block(everything), 'rewritten_query_subset': block(subset)}


def load_condition(out_dir, dataset, name, detail):
    rows = json.loads((Path(out_dir) / f'rag_{dataset}_{SUFFIX}_{name}.json').read_text(encoding='utf-8'))
    d = detail['conditions'][name]
    if len(rows) != len(d['top']):
        raise ValueError(f'{dataset} {name}: {len(rows)} rows but {len(d["top"])} retrieval logs')
    return {'rows': rows, 'top': d['top'], 'scores': d['scores']}


def analyze(out_dir, dataset):
    out_dir = Path(out_dir)
    detail = json.loads((out_dir / f'retrieval_{dataset}.json').read_text(encoding='utf-8'))
    pairs = json.loads((out_dir / f'pairs_{dataset}.json').read_text(encoding='utf-8'))
    present = [c for c in CONDITIONS if c in detail['conditions']]
    data = {c: load_condition(out_dir, dataset, c, detail) for c in present}
    changed_query = [p['rewritten'] != p['original'] for p in pairs['pairs']]
    rows = data[present[0]]['rows']
    result = {
        'dataset': dataset, 'n': len(rows), 'n_open': sum(r['answer_type'] == 'OPEN' for r in rows),
        'n_closed': sum(r['answer_type'] == 'CLOSED' for r in rows), 'n_query_changed': sum(changed_query),
        'lexicon': pairs['lexicon'], 'cost': pairs['cost'], 'definitions': DEFINITIONS,
        'conditions': {c: {**condition_metrics(d['rows'], d['scores']),
                           'mode': detail['conditions'][c]['mode'], 'query': detail['conditions'][c]['query']}
                       for c, d in data.items()},
        'comparisons': {f'{t}_vs_{c}': compare(data[t], data[c], changed_query) for t, c in PAIRS if t in data and c in data},
    }
    (out_dir / f'metrics_{dataset}.json').write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding='utf-8')
    return result


def print_summary(r):
    print(f'{LABELS[r["dataset"]]}: {r["n"]} questions ({r["n_open"]} open), {r["n_query_changed"]} with a rewritten query')
    for c, m in r['conditions'].items():
        h1, h5, si = m['hit_top1_open'], m['hit_top5_open'], m['same_image_top1']['all']
        print(f'  {c:<3} {m["mode"]:<6} {m["query"]:<9} hit@1 {h1["rate"]:.3f} ({h1["hits"]}/{h1["n"]})  '
              f'hit@5 {h5["rate"]:.3f}  same-image@1 {si["rate"]:.3f}  similarity {m["similarity_top1"]["mean"]:.4f}')
    for name, cmp in r['comparisons'].items():
        for scope, b in cmp.items():
            if not b['n']:
                continue
            d = b['hit_top1_open']['diff_pp']
            print(f'  {name} [{scope}, n={b["n"]}]: top-1 changed {b["top1_changed"]} ({b["top1_change_rate"]:.1%}); '
                  f'hit@1 {d["mean"]:+.2f} pp [{d["ci95"][0]:+.2f}, {d["ci95"][1]:+.2f}] '
                  f'(+{b["hit_top1_open"]["gained"]}/-{b["hit_top1_open"]["lost"]})' if d else
                  f'  {name} [{scope}, n={b["n"]}]: top-1 changed {b["top1_changed"]}')


def main(argv: Optional[List[str]] = None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--out-dir', required=True)
    p.add_argument('--datasets', nargs='+', choices=DATASETS, default=list(DATASETS))
    a = p.parse_args(argv)
    for dataset in a.datasets:
        if (Path(a.out_dir) / f'retrieval_{dataset}.json').is_file():
            print_summary(analyze(a.out_dir, dataset))


if __name__ == '__main__':
    main()
