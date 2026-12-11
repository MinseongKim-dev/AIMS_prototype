"""Rule-based rewriting: invariants and behaviour (CPU). Run: python experiments/query_rewriting/tests/test_rewrite.py"""
import json
import tempfile
from pathlib import Path

from _util import raises, run

from experiments.query_rewriting import rewrite as rw  # noqa: E402
from experiments.query_rewriting.qrdata import load_questions  # noqa: E402

LEX = rw.load_lexicon()


def test_abbreviation_is_expanded_in_place():
    r = rw.rewrite('Is the CXR normal?', LEX)
    assert r.text == 'Is the CXR (chest X-ray) normal?'
    assert r.applied == [{'kind': 'abbreviation', 'term': 'CXR', 'added': 'chest X-ray'}]
    assert rw.verify(r)


def test_synonym_goes_to_the_end_in_one_parenthesis():
    r = rw.rewrite('Is the heart enlarged?', LEX)
    assert r.text == 'Is the heart enlarged? (cardiomegaly; cardiac enlargement)', r.text
    assert [a['kind'] for a in r.applied] == ['synonym', 'synonym'] and rw.verify(r)


def test_literature_wording_gets_nothing_added_back():
    for q in ('Is there a fracture?', 'Is the cardiac silhouette normal?', 'Is there cardiomegaly?'):
        assert rw.rewrite(q, LEX).text == q, q


def test_spelling_variants_add_only_what_is_missing():
    assert rw.rewrite('Is this an xray?', LEX).text == 'Is this an xray? (x-ray; radiograph)'
    assert rw.rewrite('Is this a normal x-ray?', LEX).text == 'Is this a normal x-ray? (radiograph)'


def test_nothing_to_do_means_no_change():
    q = 'What is the location of the abnormality?'
    r = rw.rewrite(q, LEX)
    assert r.text == q and not r.changed and r.applied == [] and rw.verify(r)


def test_ambiguous_abbreviations_are_left_alone():
    for q in ('Is this a PA view?', 'Is the AP diameter wide?', 'Was IV contrast given?', 'Is this a US image?'):
        assert rw.rewrite(q, LEX).text == q, q


def test_word_boundaries_and_case():
    assert rw.rewrite('Is the ACTION visible?', LEX).text == 'Is the ACTION visible?'      # CT inside a word
    assert rw.rewrite('Is the ct visible?', LEX).text == 'Is the ct visible?'              # CT is case sensitive
    assert rw.rewrite('Any flair artifact?', LEX).text.endswith('(fluid-attenuated inversion recovery) artifact?')


def test_at_most_four_phrases():
    q = 'CT and MRI and CXR and GI and EKG show heart liver kidney lung'
    r = rw.rewrite(q, LEX)
    assert len(r.applied) == rw.MAX_ADDED == 4 and rw.verify(r)


def test_abbreviation_only_and_synonym_only_modes():
    q = 'Is the CT showing an enlarged heart?'
    assert rw.rewrite(q, LEX, synonyms=False).text == 'Is the CT (computed tomography) showing an enlarged heart?'
    assert rw.rewrite(q, LEX, abbreviations=False).text.endswith('(cardiomegaly; cardiac enlargement)')


def test_deterministic_and_only_insertions_on_every_vqarad_test_question():
    questions = load_questions('vqarad')
    first = [rw.rewrite(q, LEX) for q in questions]
    again = [rw.rewrite(q, LEX) for q in questions]
    assert [r.text for r in first] == [r.text for r in again]
    assert all(rw.verify(r) for r in first)
    assert all(r.text.startswith(r.original[:1]) for r in first)
    changed = [r for r in first if r.changed]
    assert 40 < len(changed) < 250, len(changed)                  # the lexicon reaches a part of the questions, not all
    assert all(len(r.applied) <= rw.MAX_ADDED for r in first)


def test_pairs_and_cost():
    pairs = rw.make_pairs(['Is the CXR normal?', 'Hello?'], LEX)
    assert pairs[0]['idx'] == 0 and pairs[0]['rewritten'].endswith('(chest X-ray) normal?') and pairs[1]['rewritten'] == 'Hello?'
    cost = rw.measure(LEX, ['Is the heart enlarged?'] * 20)
    assert cost['api_calls'] == 0 and cost['n'] == 20 and cost['mean_ms'] >= 0


def _write_lexicon(d, abbr_status='approved', syn_status='approved', abbr=None, groups=None):
    (Path(d) / 'abbreviations.json').write_text(json.dumps({
        'version': 1, 'status': abbr_status, 'entries': abbr or [{'abbr': 'CT', 'full': 'computed tomography'}]}))
    (Path(d) / 'synonyms.json').write_text(json.dumps({
        'version': 1, 'status': syn_status, 'groups': groups or [{'match': ['a b'], 'add': ['c d']}]}))


def test_a_draft_lexicon_is_refused_unless_allowed():
    with tempfile.TemporaryDirectory() as d:          # temporary lexicons: the real one may be draft or frozen
        _write_lexicon(d, abbr_status='draft', syn_status='draft')
        with raises(ValueError, match='draft'):
            rw.load_lexicon(d, require_approved=True)
        assert rw.load_lexicon(d).status == 'draft'
        _write_lexicon(d)
        approved = rw.load_lexicon(d, require_approved=True)
        assert approved.status == 'approved' and len(approved.sha256) == 64
        _write_lexicon(d, syn_status='draft')
        assert rw.load_lexicon(d).status == 'draft'                  # both files must be approved


def test_the_lexicon_hash_follows_its_content():
    with tempfile.TemporaryDirectory() as d:
        _write_lexicon(d)
        a = rw.load_lexicon(d).sha256
        _write_lexicon(d, groups=[{'match': ['a b'], 'add': ['c e']}])
        assert rw.load_lexicon(d).sha256 != a


def test_a_broken_lexicon_is_rejected():
    with tempfile.TemporaryDirectory() as d:
        _write_lexicon(d, abbr=[{'abbr': 'CT', 'full': 'x'}, {'abbr': 'CT', 'full': 'y'}])
        with raises(ValueError, match='duplicate'):
            rw.load_lexicon(d)
        _write_lexicon(d, groups=[{'match': ['only one'], 'add': []}])
        with raises(ValueError, match='non-empty'):
            rw.load_lexicon(d)
        _write_lexicon(d, abbr_status='final')
        with raises(ValueError, match='status'):
            rw.load_lexicon(d)


if __name__ == '__main__':
    run(globals())
