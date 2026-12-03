"""Table 4 draft: query rewriting, original question (A) against rule-based rewrite (B).

  python -m experiments.query_rewriting.table4 --out-dir OUT [--datasets vqarad slake]

Reads what the other stages wrote into OUT (metrics_<ds>.json, accuracy_<ds>.json, review_summary_<ds>.json; any of them
may be missing and its rows are then left out) and writes table4.md and table4.csv. Nothing is computed here: every
number, interval and definition comes from those files.
"""
import argparse
import csv
import json
from pathlib import Path
from typing import List, Optional

from .qrdata import DATASETS, LABELS

PIPELINE_ORDER = ('cfg5', 'rag5', 'rag100')


def load(out_dir, name):
    path = Path(out_dir) / name
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else None


def diff_text(d, digits=2):
    if not d:
        return '–'
    lo, hi = d['ci95']
    return f'{d["mean"]:+.{digits}f} [{lo:+.{digits}f}, {hi:+.{digits}f}]'


def pct(x, digits=1):
    return '–' if x is None else f'{100 * x:.{digits}f}'


def retrieval_rows(ds, m, arms=(('B', 'A', 'B_vs_A'),)):
    """One dict per metric and scope: dataset, key, scope, n, metric, A, B (text; only for all questions), diff, digits."""
    rows = []
    for treat, control, key in arms:
        cmp = m['comparisons'].get(key)
        if cmp is None:
            continue
        a, b = m['conditions'][control], m['conditions'][treat]
        for scope in ('all_questions', 'rewritten_query_subset'):
            blk = cmp[scope]
            if not blk['n']:
                continue
            whole = scope == 'all_questions'
            rate = lambda c, name: pct(c[name]['rate']) if whole else None
            specs = [
                ('Hit@1, open (%)', rate(a, 'hit_top1_open'), rate(b, 'hit_top1_open'), blk['hit_top1_open']['diff_pp'], 2),
                ('Hit@5, open (%)', rate(a, 'hit_top5_open'), rate(b, 'hit_top5_open'), blk['hit_top5_open']['diff_pp'], 2),
                ('same-image train QA as top-1 (%)', pct(a['same_image_top1']['all']['rate']) if whole else None,
                 pct(b['same_image_top1']['all']['rate']) if whole else None, blk['same_image_top1']['diff_pp'], 2),
                ('top-1 similarity (mean)', f'{a["similarity_top1"]["mean"]:.4f}' if whole else None,
                 f'{b["similarity_top1"]["mean"]:.4f}' if whole else None, blk['similarity_top1']['mean_diff'], 4),
                (f'top-1 changed vs {control} (% of questions)', '–', f'{100 * blk["top1_change_rate"]:.1f}', None, 2),
            ]
            rows += [{'dataset': ds, 'key': key, 'scope': scope, 'n': blk['n'], 'metric': metric, 'A': x, 'B': y,
                      'diff': diff, 'digits': digits} for metric, x, y, diff, digits in specs]
    return rows


def scope_label(r):
    return f'all questions (n={r["n"]})' if r['scope'] == 'all_questions' else f'rewritten-query subset (n={r["n"]})'


def csv_row(section, r):
    d = r['diff']
    return [section, r['dataset'], r['key'], r['scope'], r['metric'], r['A'] or '', r['B'] or '',
            '' if not d else d['mean'], '' if not d else d['ci95'][0], '' if not d else d['ci95'][1]]


def build_table(out_dir, datasets=DATASETS):
    md = ['# Table 4 (draft): query rewriting, original question (A) against rule-based rewrite (B)', '']
    csv_rows = []
    metrics = {d: load(out_dir, f'metrics_{d}.json') for d in datasets}
    accuracy = {d: load(out_dir, f'accuracy_{d}.json') for d in datasets}
    review = {d: load(out_dir, f'review_summary_{d}.json') for d in datasets}
    sample = next((m for m in metrics.values() if m), None) or next((a for a in accuracy.values() if a), None)
    if sample is None:
        raise FileNotFoundError(f'no metrics_*.json or accuracy_*.json in {out_dir}')
    lex = sample.get('lexicon') or {}
    if lex:
        md += [f'Lexicon: {lex.get("status")} v{lex.get("version")}, sha256 `{lex.get("sha256", "")[:16]}…`; '
               f'at most {lex.get("limits", {}).get("max_added")} added phrases per question. '
               'The model always receives the original question; only the retrieval query is rewritten.', '']

    md += ['## A. Retrieval (union search of the pipeline)', '',
           '| Dataset | Scope | Metric | A | B | Δ (B−A) [95% CI] |', '|---|---|---|---|---|---|']
    for ds in datasets:
        for r in retrieval_rows(LABELS[ds], metrics[ds]) if metrics[ds] else []:
            md.append(f'| {r["dataset"]} | {scope_label(r)} | {r["metric"]} | {r["A"] or "–"} | {r["B"] or "–"} | '
                      f'{diff_text(r["diff"], r["digits"])} |')
            csv_rows.append(csv_row('retrieval', r))
    md += ['', 'Hit: the normalized answer of an open question occurs, as whole words, in the retrieved caption (closed '
               'questions have no hit). Same-image: the top-1 entry is the training QA of the very image asked about, '
               'a shortcut that the VQA-RAD split allows. Differences in percentage points; the interval is a paired '
               'bootstrap over questions (10,000 resamples, seed 0).', '']

    md += ['## B. VQA accuracy (original Phi scoring; open: word recall, closed: exact)', '',
           '| Dataset | Pipeline | Split | Baseline | A | B | Δ (B−A) [95% CI] | B better / worse |', '|---|---|---|---|---|---|---|---|']
    for ds in datasets:
        acc = accuracy[ds]
        if not acc:
            continue
        for name in [p for p in PIPELINE_ORDER if p in acc['pipelines']]:
            p = acc['pipelines'][name]
            for split, comp in (('open', 'open'), ('closed', 'closed'), ('overall', 'all_questions')):
                b = p['comparison'][comp]
                base = acc['baseline'][split]
                sa, sb = p['summary']['A'][split], p['summary']['B'][split]
                md.append(f'| {LABELS[ds]} | {p["row"]} | {split} | {base:.2f} | {sa:.2f} | {sb:.2f} | '
                          f'{diff_text(b["diff_pp"])} | {b["better"]} / {b["worse"]} |')
                csv_rows.append(['accuracy', LABELS[ds], p['row'], split, 'score', f'{sa:.4f}', f'{sb:.4f}',
                                 b['diff_pp']['mean'], b['diff_pp']['ci95'][0], b['diff_pp']['ci95'][1]])
            if 'gated' in p['comparison']:
                g = p['comparison']['gated']
                md.append(f'| {LABELS[ds]} | {p["row"]} | gated questions (n={g["n"]}) | – | {g["A"]:.2f} | {g["B"]:.2f} | '
                          f'{diff_text(g["diff_pp"])} | {g["better"]} / {g["worse"]} |')
                csv_rows.append(['accuracy', LABELS[ds], p['row'], 'gated', 'score', f'{g["A"]:.4f}', f'{g["B"]:.4f}',
                                 g['diff_pp']['mean'], g['diff_pp']['ci95'][0], g['diff_pp']['ci95'][1]])
        for w in acc.get('warnings', []):
            md.append(f'| {LABELS[ds]} | warning | | | | | {w} | |')
    md += ['', 'Top-x% pipelines change only the gated questions; the overall row averages over all questions, so it is '
               'diluted by construction. The gated row is the difference where a change is possible.', '']

    md += ['## C. Side effects', '', '| Dataset | Rewritten questions | Reviewed distorted | Rewrite time | API calls |', '|---|---|---|---|---|']
    for ds in datasets:
        m, rv = metrics[ds], review[ds]
        if not m:
            continue
        cost = m['cost']
        if rv and rv['n_reviewed']:
            lo, hi = rv['distorted_ci95']
            shown = f'{rv["counts"]["distorted"]}/{rv["n_reviewed"]} ({pct(rv["distorted_rate"])}%, 95% CI {pct(lo)}–{pct(hi)}%)'
        else:
            shown = 'not reviewed yet'
        md.append(f'| {LABELS[ds]} | {m["n_query_changed"]}/{m["n"]} ({100 * m["n_query_changed"] / m["n"]:.1f}%) | {shown} | '
                  f'{cost["mean_ms"]:.3f} ms/question | {cost["api_calls"]} |')
        csv_rows.append(['side_effects', LABELS[ds], 'rewritten', '', 'n', m['n_query_changed'], m['n'], '', '', ''])
    md.append('')

    text_rows = []
    for ds in datasets:
        if metrics[ds] and 'TB_vs_TA' in metrics[ds]['comparisons']:
            text_rows += retrieval_rows(LABELS[ds], metrics[ds], (('TB', 'TA', 'TB_vs_TA'),))
    if text_rows:
        md += ['## D. Supplementary: text-only retrieval (the question text alone ranks the KB; retrieval metrics only)', '',
               '| Dataset | Scope | Metric | TA | TB | Δ (TB−TA) [95% CI] |', '|---|---|---|---|---|---|']
        for r in text_rows:
            md.append(f'| {r["dataset"]} | {scope_label(r)} | {r["metric"]} | {r["A"] or "–"} | {r["B"] or "–"} | '
                      f'{diff_text(r["diff"], r["digits"])} |')
            csv_rows.append(csv_row('text_only', r))
        md.append('')
    return '\n'.join(md), csv_rows


def write_table(out_dir, datasets=DATASETS):
    text, rows = build_table(out_dir, datasets)
    out = Path(out_dir)
    (out / 'table4.md').write_text(text + '\n', encoding='utf-8')
    with open(out / 'table4.csv', 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['section', 'dataset', 'row', 'scope', 'metric', 'A', 'B', 'diff', 'ci_low', 'ci_high'])
        w.writerows(rows)
    return text


def main(argv: Optional[List[str]] = None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--out-dir', required=True)
    p.add_argument('--datasets', nargs='+', choices=DATASETS, default=list(DATASETS))
    a = p.parse_args(argv)
    print(write_table(a.out_dir, a.datasets))


if __name__ == '__main__':
    main()
