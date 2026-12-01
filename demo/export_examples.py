"""Copy a few test-set cases into public/examples so the web page can offer them without an upload. No model needed.

  python -m demo.export_examples --dataset vqarad --image-root "VQA_RAD Image Folder" -n 6
  python -m demo.export_examples --dataset slake -n 6                    # downloads SLAKE like demo.check
  python -m demo.export_examples --dataset vqarad --image-root ... --idx 12 40 77

Test split only: the knowledge base holds train images, so retrieval never finds the case itself.
Half closed, half open, one question per image, fixed by --seed. Images are shrunk to 512 px JPEG.
Entries of other datasets already in examples.json are kept. Commit public/examples afterwards.
"""
import argparse
import json
import random
import shutil
from pathlib import Path

from PIL import Image

OUT = Path(__file__).resolve().parents[1] / 'public' / 'examples'
MAX_SIDE = 512


def choose(rows, n, seed, tags):
    """Up to n rows, closed first then open, distinct images, spreading over tags when there are any."""
    order = list(rows)
    random.Random(seed).shuffle(order)
    want = {'CLOSED': (n + 1) // 2, 'OPEN': n // 2}
    picked, images, used_tags = [], set(), set()
    for prefer_new_tag in (True, False):
        for r in order:
            kind = r['answer_type']
            if want.get(kind, 0) == 0 or r['image'] in images:
                continue
            tag = tags.get(r['idx'])
            if prefer_new_tag and tag and tag in used_tags:
                continue
            picked.append(r)
            images.add(r['image'])
            used_tags.add(tag)
            want[kind] -= 1
    for r in order:                     # one type ran short: fill with the other
        if len(picked) >= n:
            break
        if r['image'] not in images:
            picked.append(r)
            images.add(r['image'])
    return sorted(picked[:n], key=lambda r: (r['answer_type'], r['idx']))


def export(dataset, rows, images, out, n=6, seed=42, tags=None, idx=None):
    """Write out/<dataset>/<idx>.jpg and merge the entries into out/examples.json. Returns the new entries."""
    tags = tags or {}
    if idx:
        by_idx = {r['idx']: r for r in rows}
        missing = [i for i in idx if i not in by_idx]
        if missing:
            raise ValueError(f'{dataset} test has no idx {missing}')
        chosen = [by_idx[i] for i in idx]
    else:
        chosen = choose(rows, n, seed, tags)

    out = Path(out)
    folder = out / dataset
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    entries = []
    for r in chosen:
        with Image.open(Path(images) / r['image']) as im:
            im = im.convert('RGB')
            im.thumbnail((MAX_SIDE, MAX_SIDE))
            name = f'{r["idx"]:04d}.jpg'
            im.save(folder / name, 'JPEG', quality=85)
        entry = {'id': f'{dataset}:test:{r["idx"]}', 'dataset': dataset, 'image': f'{dataset}/{name}',
                 'question': r['question'], 'answer': r['answer'], 'answer_type': r['answer_type']}
        if tags.get(r['idx']):
            entry['tag'] = tags[r['idx']]
        entries.append(entry)

    index = out / 'examples.json'
    kept = json.loads(index.read_text(encoding='utf-8')) if index.is_file() else []
    kept = [e for e in kept if e.get('dataset') != dataset]
    index.write_text(json.dumps(kept + entries, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return entries


def split_tags(dataset):
    """{idx: organ or modality} for the test split, in load_split order. Empty when the source has none."""
    if dataset == 'vqarad':
        from phi35cfg.data import REPO_ROOT, VQARAD_FILES
        raw = json.loads((REPO_ROOT / 'data_common' / 'vqarad_img' / VQARAD_FILES['test']).read_text(encoding='utf-8'))
        key = 'image_organ'
    else:
        from huggingface_hub import hf_hub_download
        from phi35cfg.data import SLAKE_FILES, SLAKE_REPO
        path = hf_hub_download(SLAKE_REPO, SLAKE_FILES['test'], repo_type='dataset')
        raw = [r for r in json.loads(Path(path).read_text(encoding='utf-8')) if r.get('q_lang') == 'en']
        key = 'modality'
    return {i: str(r[key]).strip() for i, r in enumerate(raw) if r.get(key)}


def main(argv=None):
    from . import _paths  # noqa: F401
    from .datasets import DATASETS
    from phi35cfg.data import load_split

    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--dataset', choices=DATASETS, required=True)
    p.add_argument('--image-root', help='VQA-RAD image folder (required for vqarad)')
    p.add_argument('--data-root', default='/content/slake_data', help='SLAKE download folder')
    p.add_argument('-n', type=int, default=6)
    p.add_argument('--seed', type=int, default=42)
    p.add_argument('--idx', type=int, nargs='+', help='exact test questions instead of a random choice')
    p.add_argument('--out', default=str(OUT))
    a = p.parse_args(argv)
    if a.dataset == 'vqarad' and not a.image_root:
        p.error('--image-root is required for vqarad')
    rows, images = load_split(a.dataset, 'test', a.image_root, a.data_root)
    entries = export(a.dataset, rows, images, a.out, a.n, a.seed, split_tags(a.dataset), a.idx)
    for e in entries:
        print(f'{e["id"]:>18}  {e["answer_type"]:<6} {e.get("tag", ""):<8} {e["question"]}  → {e["answer"]}')
    print(f'{len(entries)} examples → {a.out}')


if __name__ == '__main__':
    main()
