"""Scan all test questions of a dataset to build and review the lexicon (design step 1).

  python -m experiments.query_rewriting.scan --dataset vqarad --out scan_vqarad.json

Only the question texts are read: no answers, no retrieval results, no accuracy. It lists
  - abbreviation-like tokens and whether the lexicon covers them, leaves them out on purpose, or has no entry
  - the most frequent words and word pairs, and whether a synonym group already matches them
  - lexicon entries that never occur in this dataset
so that a reviewer can complete the lexicon before it is frozen.
"""
import argparse
import collections
import json
import re
from pathlib import Path
from typing import List, Optional

from .qrdata import add_dataset_args, load_questions
from .rewrite import LEXICON_DIR, Lexicon, load_lexicon, rewrite

ABBR_TOKEN = re.compile(r'\b(?:[A-Z]{2,}[a-z]?|[A-Z][0-9]|[A-Z][a-z]?[A-Z][A-Za-z]*)\b')     # CT, CXR, T1, MRI, ...
WORD = re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)*")


def _stop():
    from common.build_rag_testjson import STOP
    return STOP


def abbreviation_status(token, lex: Lexicon):
    for e in lex.abbreviations:
        first = e['abbr'].split()[0]
        if token == first or (not e.get('case_sensitive', True) and token.lower() == first.lower()):
            return 'covered', e['full']
    for e in lex.excluded:
        if token == e['abbr']:
            return 'excluded', e['reason']
    return 'uncovered', ''


def scan(questions: List[str], lex: Lexicon, top=60):
    stop = _stop()
    tokens = collections.Counter(t for q in questions for t in ABBR_TOKEN.findall(q))
    abbreviations = []
    for token, count in tokens.most_common():
        status, note = abbreviation_status(token, lex)
        abbreviations.append({'token': token, 'count': count, 'status': status, 'note': note})

    words = collections.Counter()
    grams = collections.Counter()
    for q in questions:
        w = WORD.findall(q.lower())
        words.update(x for x in w if x not in stop and len(x) > 2)
        for n in (2, 3):
            grams.update(' '.join(w[i:i + n]) for i in range(len(w) - n + 1)
                         if w[i] not in stop and w[i + n - 1] not in stop)

    group_terms = [t.lower() for g in lex.groups for t in g['match'] + g['add']]
    in_group = lambda phrase: any(re.search(r'(?<![a-z0-9])' + re.escape(t) + r's?(?![a-z0-9])', phrase) for t in group_terms)
    results = [rewrite(q, lex) for q in questions]
    seen_abbr = {a['token'] for a in abbreviations}
    seen_text = ' \n '.join(questions).lower()
    return {
        'n_questions': len(questions),
        'rewritten': sum(r.changed for r in results),
        'abbreviation_tokens': abbreviations,
        'frequent_words': [{'word': w, 'count': c, 'in_synonym_group': in_group(w)} for w, c in words.most_common(top)],
        'frequent_phrases': [{'phrase': g, 'count': c, 'in_synonym_group': in_group(g)}
                             for g, c in grams.most_common(top) if c >= 2],
        'unused_abbreviations': [e['abbr'] for e in lex.abbreviations if e['abbr'].split()[0] not in seen_abbr],
        'unused_group_terms': [t for g in lex.groups for t in g['match']
                               if not re.search(r'(?<![a-z0-9])' + re.escape(t.lower()) + r's?(?![a-z0-9])', seen_text)],
    }


def print_report(dataset, result, top=25):
    print(f'{dataset}: {result["n_questions"]} questions, {result["rewritten"]} would be rewritten')
    print('abbreviation-like tokens (token count status):')
    for a in result['abbreviation_tokens'][:top]:
        print(f'  {a["token"]:<8}{a["count"]:>4}  {a["status"]:<9}{a["note"]}')
    uncovered = [a for a in result['abbreviation_tokens'] if a['status'] == 'uncovered']
    print(f'{len(uncovered)} tokens without an entry: {[a["token"] for a in uncovered]}')
    missing = [w['word'] for w in result['frequent_words'] if not w['in_synonym_group']][:top]
    print(f'frequent words not in a synonym group (candidates to review): {missing}')
    print('lexicon entries never seen here:', result['unused_abbreviations'], result['unused_group_terms'])


def main(argv: Optional[List[str]] = None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_dataset_args(p)
    p.add_argument('--lexicon', default=str(LEXICON_DIR))
    p.add_argument('--top', type=int, default=60)
    p.add_argument('--out')
    a = p.parse_args(argv)
    lex = load_lexicon(a.lexicon)
    result = scan(load_questions(a.dataset, a.slake_root), lex, a.top)
    result.update(dataset=a.dataset, lexicon={'sha256': lex.sha256, 'status': lex.status})
    print_report(a.dataset, result)
    if a.out:
        Path(a.out).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()
