"""Choosing and writing the web page's dataset examples (CPU, fake images).
Run: python demo/tests/test_export_examples.py"""
import json
import tempfile
from pathlib import Path

from PIL import Image
from _util import raises, run

from demo.export_examples import choose, export  # noqa: E402


def _split(folder, n=20):
    rows = []
    for i in range(n):
        name = f'img{i // 2}.png'                      # two questions per image
        if not (folder / name).exists():
            Image.new('RGB', (900, 600), (i * 10, 0, 0)).save(folder / name)
        rows.append({'idx': i, 'image': name, 'question': f'question {i}?', 'answer': 'yes' if i % 2 else 'lung',
                     'answer_type': 'CLOSED' if i % 2 else 'OPEN'})
    return rows


def test_choice_is_balanced_distinct_and_repeatable():
    with tempfile.TemporaryDirectory() as d:
        rows = _split(Path(d))
    picked = choose(rows, 6, 42, {})
    assert [r['answer_type'] for r in picked].count('CLOSED') == 3
    assert [r['answer_type'] for r in picked].count('OPEN') == 3
    assert len({r['image'] for r in picked}) == 6
    assert picked == choose(rows, 6, 42, {})
    assert picked != choose(rows, 6, 7, {})


def test_choice_spreads_over_tags():
    with tempfile.TemporaryDirectory() as d:
        rows = _split(Path(d))
    tags = {r['idx']: 'CHEST' if r['idx'] < 16 else ('HEAD' if r['idx'] < 18 else 'ABD') for r in rows}
    picked = choose(rows, 3, 42, tags)
    assert len({tags[r['idx']] for r in picked}) >= 2


def test_export_writes_small_images_and_keeps_other_datasets():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        images, out = root / 'images', root / 'examples'
        images.mkdir()
        rows = _split(images)
        out.mkdir()
        (out / 'examples.json').write_text(json.dumps([{'id': 'slake:test:1', 'dataset': 'slake'},
                                                       {'id': 'vqarad:old', 'dataset': 'vqarad'}]))
        entries = export('vqarad', rows, images, out, n=4, tags={1: 'CHEST'})
        saved = json.loads((out / 'examples.json').read_text())
        assert [e['id'] for e in saved][0] == 'slake:test:1'
        assert 'vqarad:old' not in [e['id'] for e in saved]
        assert saved[1:] == entries and len(entries) == 4
        for e in entries:
            assert set(e) >= {'id', 'dataset', 'image', 'question', 'answer', 'answer_type'}
            assert e['answer_type'] in ('OPEN', 'CLOSED')
            with Image.open(out / e['image']) as im:
                assert max(im.size) <= 512 and im.format == 'JPEG'
        assert sorted(p.name for p in (out / 'vqarad').iterdir()) == sorted(Path(e['image']).name for e in entries)


def test_exact_idx():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        rows = _split(root)
        entries = export('slake', rows, root, root / 'out', idx=[3, 8], tags={3: 'CT'})
        assert [e['id'] for e in entries] == ['slake:test:3', 'slake:test:8']
        assert entries[0]['tag'] == 'CT' and 'tag' not in entries[1]
        with raises(ValueError, match='no idx'):
            export('slake', rows, root, root / 'out', idx=[99])


if __name__ == '__main__':
    run(globals())
