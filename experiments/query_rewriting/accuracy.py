"""VQA accuracy of the query rewriting experiment (design step 4, section 4.2).

  python -m experiments.query_rewriting.accuracy run     --dataset vqarad ... --pipelines cfg5 rag5 [--dry-run]
  python -m experiments.query_rewriting.accuracy analyze --dataset vqarad ... --out-dir OUT

`run` calls `python -m phi35cfg.infer` once per (pipeline, condition) with the retrieval file of condition A or B and
nothing else different: same adapter, same entropy gate, same decoding settings. Runs resume after an interruption.
`analyze` merges every run into the baseline predictions (a top-x% run replaces only its selected questions, exactly
like `phi35cfg.evaluate report`), scores per question with the original Phi scoring (common.vqa_scoring.score_phi) and
writes accuracy_<dataset>.json: open / closed / overall for A and B and the difference B - A with a 95% paired bootstrap
interval (10,000 resamples, seed 0: the formula of phi35cfg.evaluate.paired_ci) for all questions, open, closed, the
gated questions and the questions whose query / top-1 caption changed.

It refuses to compare two runs whose configuration differs in anything but the retrieval file (the fixed controls).
phi35cfg.infer and phi35cfg.evaluate are never imported here: they need torch, and `analyze` must run on a laptop.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import List, Optional

import numpy as np

from .metrics import paired_bootstrap
from .qrdata import DATASETS, DEFAULT_SLAKE_ROOT, LABELS, REPO, _paths
from .retrieve import SUFFIX

PIPELINES = {                       # name: (phi35cfg.infer --mode, gated by entropy, row name of the team's tables)
    'rag5': ('rag', True, 'RAG-5'),
    'cfg5': ('expert_cfg', True, 'ExpertCFG-5'),
    'rag100': ('rag', False, 'RAG-100'),
}
CONDITIONS = ('A', 'B')
# configuration keys that may differ between an A run and a B run: the retrieval file and what is recorded about the machine
FREE_KEYS = ('retrieval', 'retrieval_sha256', 'runtime')


def retrieval_path(out_dir, dataset, condition):
    return Path(out_dir) / f'rag_{dataset}_{SUFFIX}_{condition}.json'


def run_path(out_dir, dataset, pipeline, condition):
    return Path(out_dir) / 'runs' / f'{dataset}_{pipeline}_{condition}.jsonl'


def infer_command(a, pipeline, condition):
    """The argv of one phi35cfg.infer run."""
    mode, gated, _ = PIPELINES[pipeline]
    cmd = [sys.executable, '-m', 'phi35cfg.infer', '--mode', mode, '--dataset', a.dataset,
           '--base-dir', a.base_dir, '--adapter', a.adapter,
           '--retrieval', str(retrieval_path(a.out_dir, a.dataset, condition)),
           '--output', str(run_path(a.out_dir, a.dataset, pipeline, condition))]
    cmd += ['--image-root', a.image_root] if a.dataset == 'vqarad' else ['--data-root', a.data_root]
    if gated:
        cmd += ['--entropy', a.entropy, '--top-percent', str(a.top_percent), '--predictions-name', a.predictions_name]
    if mode == 'expert_cfg':
        for flag in ('gamma', 'alpha', 'beta', 'delta'):
            if getattr(a, flag) is not None:
                cmd += [f'--{flag}', str(getattr(a, flag))]
    if a.limit:
        cmd += ['--limit', str(a.limit)]
    return cmd


def commands(a):
    """All runs, in an order where A and B of one pipeline finish together."""
    return [(p, c, infer_command(a, p, c)) for p in a.pipelines for c in CONDITIONS]


def do_run(a):
    for pipeline, condition, cmd in commands(a):
        if not retrieval_path(a.out_dir, a.dataset, condition).is_file():
            raise FileNotFoundError(f'{retrieval_path(a.out_dir, a.dataset, condition)}: run retrieve first')
    env = dict(os.environ)
    env['PYTHONPATH'] = os.pathsep.join([str(_paths.ROOT / 'phi35'), str(_paths.ROOT), str(REPO), env.get('PYTHONPATH', '')])
    for pipeline, condition, cmd in commands(a):
        print(f'[{pipeline} {condition}]', ' '.join(cmd), flush=True)
        if a.dry_run:
            continue
        run_path(a.out_dir, a.dataset, pipeline, condition).parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(cmd, check=True, env=env)


# ───────────────────────────────────────────── analysis ─────────────────────────────────────────────
def gate_ids(entropy, n, percent):
    """idx of the top-percent highest-entropy questions: the rule of phi35cfg.infer.select_ids (23 of 451, 53 of 1061)."""
    from common.gating import select_top_percent
    return sorted(select_top_percent([entropy.get(i) for i in range(n)], percent))


def read_entropy(path, dataset, n, predictions):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    name = Path(path).name
    if data.get('dataset') != dataset:
        raise ValueError(f'{name}: entropy of dataset {data.get("dataset")!r}, expected {dataset!r}')
    if predictions is not None and data.get('predictions') != predictions:
        raise ValueError(f'{name}: computed on predictions {data.get("predictions")!r}, expected {predictions!r}')
    values = data['entropy']
    if set(values) != {str(i) for i in range(n)}:
        raise ValueError(f'{name}: {len(values)} entries; the keys must be exactly 0..{n - 1}')
    return {int(k): v for k, v in values.items()}


def read_run(path, rows, targets, mode):
    """(records by idx, configuration of the run). The run must hold exactly its target questions, all in `mode`."""
    from phi35cfg.data import check_records, read_predictions
    path = Path(path)
    records = read_predictions(path)
    wrong = sorted({str(r.get('mode')) for r in records.values() if r.get('mode') != mode})
    if wrong:
        raise ValueError(f'{path.name}: expected mode {mode!r}, found {wrong}')
    check_records(rows, records, path.name)
    missing, extra = sorted(set(targets) - set(records)), sorted(set(records) - set(targets))
    if missing or extra:
        raise ValueError(f'{path.name} does not match its target questions: missing {len(missing)} {missing[:5]}, '
                         f'unexpected {len(extra)} {extra[:5]}')
    meta = Path(str(path) + '.meta.json')
    if not meta.is_file():
        raise ValueError(f'{path.name}: no .meta.json next to the run (the configuration is unknown)')
    return records, json.loads(meta.read_text(encoding='utf-8'))


def control_differences(meta_a, meta_b):
    """Configuration keys in which the A run and the B run differ, apart from the retrieval file itself."""
    keys = (set(meta_a) | set(meta_b)) - set(FREE_KEYS)
    return sorted(k for k in keys if meta_a.get(k) != meta_b.get(k))


def environment(meta):
    versions = (meta.get('runtime') or {}).get('versions', {})
    return {**{k: versions.get(k, '') for k in ('transformers', 'peft', 'torch')}, 'gpu': (meta.get('runtime') or {}).get('gpu', '')}


def _score_vector(base, run, scorer):
    merged = {**base, **run}
    return np.array([scorer(merged[i]) for i in sorted(merged)]), [merged[i]['prediction'] for i in sorted(merged)]


def _block(idx, sa, sb, pa, pb):
    if not idx:
        return {'n': 0}
    a, b = sa[idx], sb[idx]
    return {'n': len(idx), 'A': float(a.mean() * 100), 'B': float(b.mean() * 100),
            'diff_pp': paired_bootstrap(b, a, scale=100),
            'better': int((b > a).sum()), 'worse': int((b < a).sum()), 'same': int((b == a).sum()),
            'prediction_changed': int(sum(pa[i].strip().lower() != pb[i].strip().lower() for i in idx))}


def compare_pipeline(rows, base_records, pipeline, runs, gate, subsets):
    """Everything about one pipeline from its A run and B run (dicts of records by idx)."""
    from common import vqa_scoring as vs
    base = {i: r for i, r in enumerate(base_records)}
    sa, pa = _score_vector(base, runs['A'], vs.score_phi)
    sb, pb = _score_vector(base, runs['B'], vs.score_phi)
    n = len(rows)
    kinds = [r['answer_type'] for r in rows]
    everything = list(range(n))
    blocks = {'all_questions': everything,
              'open': [i for i in everything if kinds[i] == 'OPEN'],
              'closed': [i for i in everything if kinds[i] == 'CLOSED']}
    if gate is not None:
        blocks['gated'] = list(gate)
        blocks['gated_open'] = [i for i in gate if kinds[i] == 'OPEN']
        blocks['gated_closed'] = [i for i in gate if kinds[i] == 'CLOSED']
    gated_set = set(gate or ())
    for name, idx in subsets.items():
        blocks[name] = list(idx) if gate is None else [i for i in idx if i in gated_set]
    out = {name: _block(idx, sa, sb, pa, pb) for name, idx in blocks.items()}
    merged = lambda run: [{**base, **run}[i] for i in range(n)]
    return {'mode': PIPELINES[pipeline][0], 'row': PIPELINES[pipeline][2], 'n_gated': None if gate is None else len(gate),
            'summary': {c: vs.summarize(merged(runs[c]), vs.score_phi) for c in CONDITIONS},
            'comparison': out}


def _subsets(out_dir, dataset, n):
    """Index sets by what the rewriting did: the query changed / the top-1 caption changed."""
    out = {}
    pairs = Path(out_dir) / f'pairs_{dataset}.json'
    if pairs.is_file():
        data = json.loads(pairs.read_text(encoding='utf-8'))['pairs']
        out['query_changed'] = [i for i, p in enumerate(data) if p['rewritten'] != p['original']]
    files = [retrieval_path(out_dir, dataset, c) for c in CONDITIONS]
    if all(f.is_file() for f in files):
        a, b = (json.loads(f.read_text(encoding='utf-8')) for f in files)
        if len(a) == len(b) == n:
            out['top1_caption_changed'] = [i for i in range(n) if a[i]['top_k_captions'][0] != b[i]['top_k_captions'][0]]
    return out


def analyze(a):
    from common import vqa_scoring as vs
    from phi35cfg.data import align, file_sha256, load_split, read_predictions
    rows, _ = load_split(a.dataset, 'test', data_root=a.data_root, check_images=False)
    n = len(rows)
    base_records = align(rows, read_predictions(a.baseline).values(), Path(a.baseline).name)
    gate = None
    entropy_info = None
    if any(PIPELINES[p][1] for p in a.pipelines):
        if not a.entropy:
            raise ValueError('--entropy is required for the gated pipelines (rag5, cfg5)')
        entropy = read_entropy(a.entropy, a.dataset, n, a.predictions_name)
        gate = gate_ids(entropy, n, a.top_percent)
        entropy_info = {'file': Path(a.entropy).name, 'sha256': file_sha256(a.entropy), 'top_percent': a.top_percent,
                        'n_gated': len(gate), 'predictions': a.predictions_name}
    subsets = _subsets(a.out_dir, a.dataset, n)

    result = {'dataset': a.dataset, 'n': n, 'scoring': 'phi (open: word recall, closed: exact)',
              'ci': '95% paired bootstrap, 10000 resamples, seed 0', 'baseline': vs.summarize(base_records, vs.score_phi),
              'gate': entropy_info, 'subset_sizes': {k: len(v) for k, v in subsets.items()}, 'pipelines': {},
              'controls': {}, 'warnings': [], 'rule': 'compliant'}
    for pipeline in a.pipelines:
        mode, gated, _ = PIPELINES[pipeline]
        targets = set(gate) if gated else set(range(n))
        runs, metas = {}, {}
        for c in CONDITIONS:
            path = run_path(a.out_dir, a.dataset, pipeline, c)
            if not path.is_file():
                raise FileNotFoundError(f'{path}: run `accuracy run` first')
            runs[c], metas[c] = read_run(path, rows, targets, mode)
        differs = control_differences(metas['A'], metas['B'])
        if differs:
            raise ValueError(f'{pipeline}: the A and B runs differ in {differs}; only the retrieval file may differ')
        envs = {c: environment(metas[c]) for c in CONDITIONS}
        if envs['A'] != envs['B']:
            result['warnings'].append(f'{pipeline}: A and B ran in different environments {envs}')
        result['pipelines'][pipeline] = compare_pipeline(rows, base_records, pipeline, runs, gate if gated else None, subsets)
        result['controls'][pipeline] = {
            'identical_apart_from_retrieval': True, 'env': envs['A'],
            'config': {k: v for k, v in metas['A'].items() if k not in FREE_KEYS},
            'retrieval_sha256': {c: metas[c].get('retrieval_sha256', '') for c in CONDITIONS},
            'adapter_sha256': metas['A'].get('adapter_sha256', ''), 'cfg': metas['A'].get('cfg')}
    out = Path(a.out_dir) / f'accuracy_{a.dataset}.json'
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding='utf-8')
    return result


def print_summary(r):
    print(f'{LABELS[r["dataset"]]}: {r["n"]} questions | baseline open {r["baseline"]["open"]:.2f} '
          f'closed {r["baseline"]["closed"]:.2f} overall {r["baseline"]["overall"]:.2f}')
    for name, p in r['pipelines'].items():
        print(f'  {p["row"]} ({name}, gate {p["n_gated"] if p["n_gated"] is not None else "none"})')
        for c in CONDITIONS:
            s = p['summary'][c]
            print(f'    {c}: open {s["open"]:.2f}  closed {s["closed"]:.2f}  overall {s["overall"]:.2f}')
        for scope, b in p['comparison'].items():
            d = b.get('diff_pp')
            if d:
                print(f'    B-A {scope:<22} n={b["n"]:<5} {d["mean"]:+.2f} pp [{d["ci95"][0]:+.2f}, {d["ci95"][1]:+.2f}]  '
                      f'better {b["better"]} worse {b["worse"]} same {b["same"]}')
    for w in r['warnings']:
        print('  WARNING:', w)


def build_parser():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='command', required=True)
    for name in ('run', 'analyze'):
        s = sub.add_parser(name)
        s.add_argument('--dataset', choices=DATASETS, required=True)
        s.add_argument('--out-dir', required=True, help='folder of retrieve.py (rag_*_A/B.json); runs go to OUT/runs')
        s.add_argument('--pipelines', nargs='+', choices=list(PIPELINES), default=['cfg5', 'rag5'])
        s.add_argument('--entropy', help='entropy.json of the baseline predictions (gate of rag5 / cfg5)')
        s.add_argument('--predictions-name', help='release name the entropy file must have been computed on')
        s.add_argument('--top-percent', type=float, default=5.0)
        s.add_argument('--data-root', default=DEFAULT_SLAKE_ROOT)
    r = sub.choices['run']
    r.add_argument('--base-dir', required=True)
    r.add_argument('--adapter', required=True)
    r.add_argument('--image-root', help='VQA-RAD image folder')
    for flag in ('gamma', 'alpha', 'beta', 'delta'):
        r.add_argument(f'--{flag}', type=float, help='expert_cfg setting (default: phi35cfg.infer\'s)')
    r.add_argument('--limit', type=int, help='first N questions of each run: a trial only')
    r.add_argument('--dry-run', action='store_true', help='print the commands only')
    sub.choices['analyze'].add_argument('--baseline', required=True, help='released test_predictions.json of the baseline')
    return p


def main(argv: Optional[List[str]] = None):
    p = build_parser()
    a = p.parse_args(argv)
    if a.command == 'run':
        gated = [x for x in a.pipelines if PIPELINES[x][1]]
        if gated and not (a.entropy and a.predictions_name):
            p.error('rag5 / cfg5 need --entropy and --predictions-name')
        if a.dataset == 'vqarad' and not a.image_root:
            p.error('--image-root is required for vqarad')
        do_run(a)
    else:
        print_summary(analyze(a))


if __name__ == '__main__':
    main()
