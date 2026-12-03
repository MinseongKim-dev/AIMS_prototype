"""Retrieval for the query rewriting experiment (design steps 3-4): one retrieval file per condition.

  python -m experiments.query_rewriting.retrieve --kb-dir KB --vqarad-image-root IMAGES --out-dir OUT \\
      [--released-dir DIR_WITH_rag_*_v2.json] [--datasets vqarad slake] [--allow-draft]

Conditions (all with the same KB, the same BiomedCLIP encoder and the same query image features):
  A   union search, the original question          the control; must equal the released rag_*_v2.json
  B   union search, the rewritten question          the treatment
  TA  text-only search, the original question       supplementary arm: the question text decides the ranking
  TB  text-only search, the rewritten question      (retrieval metrics only, no accuracy run)

The files are in the team format (read by phi35cfg.infer --retrieval). `question` stays the original, because
phi35cfg checks it against the split; the text that was embedded is stored under `retrieval_query`. The file
highlights (qmatch_highlights) are computed from the original question in every condition, so a difference
between A and B comes from the retrieved captions alone.
"""
import argparse
import json
import os
import time
from pathlib import Path
from typing import List, Optional

import numpy as np

from .qrdata import DATASETS, LABELS, DEFAULT_SLAKE_ROOT, image_dir, sha256_file, test_rows
from .rewrite import LEXICON_DIR, lexicon_meta, load_lexicon, make_pairs, measure

K = 5
SUFFIX = 'peir_roco_trainqa_v2'
CONDITIONS = {                      # name: (search mode, which question text is embedded)
    'A': ('union', 'original'),
    'B': ('union', 'rewritten'),
    'TA': ('text', 'original'),
    'TB': ('text', 'rewritten'),
}
PARITY_FIELDS = ('top_k_captions', 'top_k_sources', 'highlights', 'top1_same_image')


def union_scores(kb, qfeat, qtxt):
    """The score of KB.retrieve(mode='union'): trainqa rows by image-image similarity, the others by image-text,
    then the larger of that and the question-text similarity."""
    s_img = np.where(kb.has_img, kb.img_mat @ qfeat, kb.mat @ qfeat)
    return np.maximum(s_img, kb.mat @ qtxt)


class ScoredKB:
    """The team's KB, plus a log of the indices and scores of every retrieval. 'union' and 'cross' rank exactly as
    KB.retrieve does; 'text' (this experiment's supplementary arm) ranks by question text against KB text only."""

    def __init__(self, kb):
        self.kb = kb
        self.log = []

    def __getattr__(self, name):
        return getattr(self.kb, name)

    def retrieve(self, qfeat, k=K, qtxt=None, mode='cross'):
        if mode == 'text':
            score = self.kb.mat @ qtxt
            top = np.argsort(score)[::-1][:k]
        else:
            top = self.kb.retrieve(qfeat, k, qtxt=qtxt, mode=mode)
            score = union_scores(self.kb, qfeat, qtxt) if mode == 'union' else self.kb.mat @ qfeat
        self.log.append(([int(i) for i in top], [float(score[i]) for i in top]))
        return top


def query_text_features(enc, pairs):
    """(original, rewritten) question embeddings. A question that was not rewritten reuses the very same vector,
    so conditions A and B cannot differ for it."""
    original = np.asarray(enc.text([p['original'] for p in pairs]), dtype=np.float32)
    rewritten = original.copy()
    changed = [i for i, p in enumerate(pairs) if p['rewritten'] != p['original']]
    if changed:
        rewritten[changed] = np.asarray(enc.text([pairs[i]['rewritten'] for i in changed]), dtype=np.float32)
    return original, rewritten


def retrieve_condition(rows, qfeats, kb, hl_index, qtxts, mode, k=K):
    from common.build_rag_testjson import rows_with_rag
    skb = ScoredKB(kb)
    out = rows_with_rag(rows, qfeats, skb, hl_index, k=k, qtxts=qtxts, mode=mode)
    return out, [t for t, _ in skb.log], [s for _, s in skb.log]


def compare_with_released(ours, released):
    """How well condition A reproduces a released retrieval file (same rows, same fields)."""
    if len(ours) != len(released):
        raise ValueError(f'{len(ours)} rows against {len(released)} in the released file')
    for i, (a, b) in enumerate(zip(ours, released)):
        if (a['img_id'], a['question']) != (b['img_id'], b['question']):
            raise ValueError(f'row {i} is another question in the released file')
    same = {f: sum(a[f] == b[f] for a, b in zip(ours, released)) for f in PARITY_FIELDS}
    top1 = sum(a['top_k_captions'][0] == b['top_k_captions'][0] for a, b in zip(ours, released))
    n = len(ours)
    return {'n': n, 'top1_caption_same': top1, 'top1_caption_rate': top1 / n,
            **{f'{f}_same': c for f, c in same.items()},
            'first_mismatches': [i for i, (a, b) in enumerate(zip(ours, released))
                                 if a['top_k_captions'][0] != b['top_k_captions'][0]][:10]}


def run_dataset(dataset, enc, kb, hl_index, lex, out_dir, image_root=None, slake_root=DEFAULT_SLAKE_ROOT,
                conditions=tuple(CONDITIONS), released=None, limit=None, min_parity=0.99, k=K):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = test_rows(dataset, slake_root)
    if limit:
        rows = rows[:limit]
    questions = [r['question'] for r in rows]
    pairs = make_pairs(questions, lex)
    cost = measure(lex, questions)
    (out_dir / f'pairs_{dataset}.json').write_text(json.dumps(
        {'dataset': dataset, 'lexicon': lexicon_meta(lex), 'cost': cost, 'pairs': pairs}, ensure_ascii=False, indent=1),
        encoding='utf-8')

    root = image_dir(dataset, image_root, slake_root)
    unique = sorted({r['img_id'] for r in rows})
    qfeats = dict(zip(unique, enc.images([os.path.join(root, u) for u in unique])))
    original, rewritten = query_text_features(enc, pairs)
    texts = {'original': original, 'rewritten': rewritten}

    detail, files, summary = {}, {}, {'dataset': dataset, 'n': len(rows),
                                      'n_query_changed': sum(p['rewritten'] != p['original'] for p in pairs)}
    for name in conditions:
        mode, which = CONDITIONS[name]
        out, top, scores = retrieve_condition(rows, qfeats, kb, hl_index, texts[which], mode, k)
        queries = [p[which] for p in pairs]
        out = [{**r, 'retrieval_query': q} for r, q in zip(out, queries)]
        path = out_dir / f'rag_{dataset}_{SUFFIX}_{name}.json'
        path.write_text(json.dumps(out, ensure_ascii=False), encoding='utf-8')
        files[name] = {'file': path.name, 'sha256': sha256_file(path)}
        detail[name] = {'mode': mode, 'query': which, 'top': top, 'scores': scores}
        if name == 'A' and released:
            released_rows = json.loads(Path(released).read_text(encoding='utf-8'))
            if limit:                       # a trial holds the first N rows: compare those, not all of the released file
                released_rows = released_rows[:limit]
            parity = compare_with_released(out, released_rows)
            (out_dir / f'parity_{dataset}.json').write_text(json.dumps(parity, indent=1), encoding='utf-8')
            summary['parity'] = parity
            if parity['top1_caption_rate'] < min_parity:
                raise RuntimeError(
                    f'{LABELS[dataset]}: condition A reproduces only {parity["top1_caption_same"]}/{parity["n"]} top-1 captions '
                    f'of {Path(released).name} (need {min_parity:.0%}). Stop: the KB, the encoder or the images differ from the '
                    f'released run; first mismatches at rows {parity["first_mismatches"]}')
    (out_dir / f'retrieval_{dataset}.json').write_text(json.dumps({'k': k, 'conditions': detail}), encoding='utf-8')
    summary.update(files=files, cost=cost, limit=limit)
    return summary


def main(argv: Optional[List[str]] = None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--kb-dir', required=True, help='folder with kb.npz and kb.json (python -m demo.kb)')
    p.add_argument('--out-dir', required=True)
    p.add_argument('--datasets', nargs='+', choices=DATASETS, default=list(DATASETS))
    p.add_argument('--vqarad-image-root', help='VQA-RAD image folder (needed for vqarad)')
    p.add_argument('--slake-root', default=DEFAULT_SLAKE_ROOT)
    p.add_argument('--released-dir', help='folder with the released rag_<dataset>_peir_roco_trainqa_v2.json (parity check of A)')
    p.add_argument('--conditions', nargs='+', choices=list(CONDITIONS), default=list(CONDITIONS))
    p.add_argument('--lexicon', default=str(LEXICON_DIR))
    p.add_argument('--allow-draft', action='store_true', help='trial run with a lexicon that is not approved')
    p.add_argument('--min-parity', type=float, default=0.99)
    p.add_argument('--limit', type=int, help='first N questions only: a trial; the files cannot be used for accuracy runs')
    a = p.parse_args(argv)
    if 'vqarad' in a.datasets and not a.vqarad_image_root:
        p.error('--vqarad-image-root is required for vqarad')

    from common.build_rag_testjson import Encoder
    from demo.kb import load_kb
    lex = load_lexicon(a.lexicon, require_approved=not a.allow_draft)
    kb, hl_index = load_kb(a.kb_dir)
    enc = Encoder()
    meta = {'lexicon': lexicon_meta(lex), 'kb': {f: sha256_file(Path(a.kb_dir) / f) for f in ('kb.npz', 'kb.json')},
            'encoder': 'BiomedCLIP-PubMedBERT_256-vit_base_patch16_224', 'k': K, 'created': time.strftime('%Y-%m-%d %H:%M:%S'),
            'datasets': {}}
    for dataset in a.datasets:
        released = None
        if a.released_dir:
            released = Path(a.released_dir) / f'rag_{dataset}_{SUFFIX}.json'
            if not released.is_file():
                p.error(f'{released} not found')
        s = run_dataset(dataset, enc, kb, hl_index, lex, a.out_dir, a.vqarad_image_root, a.slake_root,
                        a.conditions, released, a.limit, a.min_parity)
        meta['datasets'][dataset] = s
        parity = s.get('parity')
        print(f'{LABELS[dataset]}: {s["n"]} questions, {s["n_query_changed"]} rewritten | ' + (
            f'parity of A with the released file: top-1 caption {parity["top1_caption_same"]}/{parity["n"]}, '
            f'highlights {parity["highlights_same"]}/{parity["n"]}' if parity else 'no released file: A not checked'))
    Path(a.out_dir, 'meta_retrieval.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding='utf-8')
    print('written to', a.out_dir)


if __name__ == '__main__':
    main()
