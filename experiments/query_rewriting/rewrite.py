"""Rule-based rewriting of a question for retrieval (condition B of the query rewriting experiment).

  python -m experiments.query_rewriting.rewrite --dataset vqarad --out pairs_vqarad.json [--allow-draft]

The model still receives the original question: only the text that is embedded for retrieval changes.
Two rules, both from the experiment design:
  abbreviation  an abbreviation gets its full name in parentheses, in place:   CXR -> CXR (chest X-ray)
  synonym       when the question names a finding / organ / modality in everyday wording, the literature wording is
                appended in one parenthesis at the end:   Is the heart enlarged? -> Is the heart enlarged? (cardiomegaly; ...)
Nothing is ever removed or replaced, so deleting the inserted text gives the original question back
(`verify`). The answer and the retrieved caption are never used. One question gets at most MAX_ADDED phrases.
"""
import argparse
import hashlib
import json
import re
import statistics
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

LEXICON_DIR = Path(__file__).resolve().parent / 'lexicon'
FILES = ('abbreviations.json', 'synonyms.json')
STATUSES = ('draft', 'approved')
MAX_ADDED = 4          # phrases added to one question (abbreviation expansions and synonyms together)
MAX_PER_GROUP = 2      # synonyms taken from one group


@dataclass
class Lexicon:
    abbreviations: List[dict]
    groups: List[dict]                  # {'match': [...], 'add': [...]}
    status: str
    sha256: str
    version: int
    excluded: List[dict] = field(default_factory=list)       # abbreviations kept out on purpose (ambiguous)
    _abbr_patterns: list = field(default_factory=list, repr=False)
    _group_patterns: list = field(default_factory=list, repr=False)


@dataclass
class Rewritten:
    original: str
    text: str
    segments: List[tuple]          # (text, inserted): joining all gives `text`, joining the non-inserted gives `original`
    applied: List[dict]            # {'kind': 'abbreviation' | 'synonym', 'term': what matched, 'added': phrase}

    @property
    def changed(self) -> bool:
        return self.text != self.original


def _term_pattern(term, flags=0, plural=False):
    body = r'\s+'.join(re.escape(part) for part in term.split())
    return re.compile(r'(?<![A-Za-z0-9])' + body + (r's?' if plural else '') + r'(?![A-Za-z0-9])', flags)


def load_lexicon(directory=LEXICON_DIR, require_approved=False) -> Lexicon:
    directory = Path(directory)
    raw = {name: (directory / name).read_bytes() for name in FILES}
    abbreviations, synonyms = (json.loads(raw[name].decode('utf-8')) for name in FILES)
    for name, data in zip(FILES, (abbreviations, synonyms)):
        if data.get('status') not in STATUSES:
            raise ValueError(f'{name}: status must be one of {STATUSES}, got {data.get("status")!r}')
    entries = abbreviations['entries']
    seen = set()
    for e in entries:
        key = e['abbr'] if e.get('case_sensitive', True) else e['abbr'].lower()
        if not e['abbr'].strip() or not e['full'].strip() or key in seen:
            raise ValueError(f'abbreviations.json: empty or duplicate entry {e!r}')
        seen.add(key)
    groups = [{'match': g.get('match') or [], 'add': g.get('add') or []} for g in synonyms['groups']]
    for g in groups:
        terms = g['match'] + g['add']
        if not g['match'] or not g['add'] or any(not isinstance(t, str) or not t.strip() for t in terms):
            raise ValueError(f'synonyms.json: a group needs non-empty `match` and `add` lists of non-empty terms: {g!r}')
    status = 'approved' if abbreviations['status'] == synonyms['status'] == 'approved' else 'draft'
    if require_approved and status != 'approved':
        raise ValueError('the lexicon is a draft: freeze it (status "approved" in both files) after the review, '
                         'or pass --allow-draft for a trial run')
    digest = hashlib.sha256()
    for name in FILES:
        digest.update(raw[name])
    lex = Lexicon(entries, groups, status, digest.hexdigest(), min(abbreviations['version'], synonyms['version']),
                  excluded=abbreviations.get('excluded', []))
    lex._abbr_patterns = [_term_pattern(e['abbr'], 0 if e.get('case_sensitive', True) else re.I) for e in entries]
    lex._group_patterns = [[_term_pattern(t, re.I, plural=True) for t in g['match']] for g in groups]
    return lex


def _present(text_lower, phrase):
    return _term_pattern(phrase.lower(), re.I, plural=True).search(text_lower) is not None


def rewrite(question: str, lex: Lexicon, abbreviations=True, synonyms=True) -> Rewritten:
    added = []                                   # phrases counted against MAX_ADDED
    applied = []
    segments = []
    pos = 0
    if abbreviations:
        found = []
        for entry, pattern in zip(lex.abbreviations, lex._abbr_patterns):
            m = pattern.search(question)         # the first occurrence only
            if m:
                found.append((m.start(), m.end(), entry))
        for start, end, entry in sorted(found, key=lambda f: f[0]):
            if len(added) >= MAX_ADDED:
                break
            segments.append((question[pos:end], False))
            segments.append((f' ({entry["full"]})', True))
            pos = end
            added.append(entry['full'])
            applied.append({'kind': 'abbreviation', 'term': question[start:end], 'added': entry['full']})
    segments.append((question[pos:], False))

    if synonyms and len(added) < MAX_ADDED:
        context = ' '.join([''.join(t for t, _ in segments)] + added).lower()      # what the text already says
        planned = []
        for group, patterns in zip(lex.groups, lex._group_patterns):
            hit = next((t for t, p in zip(group['match'], patterns) if p.search(question)), None)
            if hit is None:
                continue
            taken = 0
            for term in group['add']:
                if taken >= MAX_PER_GROUP or len(added) + len(planned) >= MAX_ADDED:
                    break
                if _present(context + ' ' + ' '.join(planned).lower(), term):
                    continue
                planned.append(term)
                taken += 1
                applied.append({'kind': 'synonym', 'term': hit, 'added': term})
        if planned:
            segments.append((' (' + '; '.join(planned) + ')', True))
    text = ''.join(t for t, _ in segments)
    return Rewritten(question, text, [s for s in segments if s[0]], applied)


def verify(result: Rewritten) -> bool:
    """The invariant of the rewriting: only insertions were made."""
    return (''.join(t for t, _ in result.segments) == result.text
            and ''.join(t for t, ins in result.segments if not ins) == result.original)


def measure(lex: Lexicon, questions, repeat=1):
    """Rewriting time per question in milliseconds. The rules call no model and no API."""
    times = []
    for q in questions:
        start = time.perf_counter()
        for _ in range(repeat):
            rewrite(q, lex)
        times.append((time.perf_counter() - start) / repeat * 1000)
    times.sort()
    return {'n': len(times), 'mean_ms': statistics.fmean(times), 'median_ms': statistics.median(times),
            'p95_ms': times[min(len(times) - 1, int(0.95 * len(times)))], 'total_ms': sum(times), 'api_calls': 0}


def make_pairs(questions, lex: Lexicon):
    pairs = []
    for i, q in enumerate(questions):
        r = rewrite(q, lex)
        if not verify(r):
            raise AssertionError(f'rewriting changed more than insertions: {q!r} -> {r.text!r}')
        pairs.append({'idx': i, 'original': q, 'rewritten': r.text, 'applied': r.applied})
    return pairs


def lexicon_meta(lex: Lexicon):
    return {'sha256': lex.sha256, 'status': lex.status, 'version': lex.version,
            'limits': {'max_added': MAX_ADDED, 'max_per_group': MAX_PER_GROUP}}


def main(argv: Optional[List[str]] = None):
    from .qrdata import load_questions, add_dataset_args
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_dataset_args(p)
    p.add_argument('--lexicon', default=str(LEXICON_DIR))
    p.add_argument('--allow-draft', action='store_true', help='trial run with a lexicon that is not approved')
    p.add_argument('--out')
    a = p.parse_args(argv)
    lex = load_lexicon(a.lexicon, require_approved=not a.allow_draft)
    questions = load_questions(a.dataset, a.slake_root)
    pairs = make_pairs(questions, lex)
    changed = [x for x in pairs if x['rewritten'] != x['original']]
    cost = measure(lex, questions)
    print(f'{a.dataset}: {len(changed)}/{len(pairs)} questions rewritten ({100 * len(changed) / len(pairs):.1f}%) | '
          f'lexicon {lex.status} {lex.sha256[:12]} | {cost["mean_ms"]:.3f} ms/question, API calls 0')
    for x in changed[:8]:
        print(f'  {x["original"]}\n  -> {x["rewritten"]}')
    if a.out:
        Path(a.out).write_text(json.dumps({'dataset': a.dataset, 'lexicon': lexicon_meta(lex), 'cost': cost,
                                           'pairs': pairs}, ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()
