"""Does the demo behave like the evaluation? Runs test questions through demo.run (GPU).

  python -m demo.check --dataset vqarad --image-root IMAGES --rag rag_vqarad_..._v2.json --predictions test_predictions.json -n 20
  python -m demo.check --dataset slake --rag rag_slake_..._v2.json --predictions test_predictions.json -n 20

Compares, per question: the retrieved top-1 caption and highlights with the retrieval file, and the
baseline answer with the released predictions. Gate, environment variables: see demo/run.py.
"""
import argparse
import json
import sys
from pathlib import Path

from PIL import Image

from . import _paths  # noqa: F401
from .datasets import DATASETS
from .run import load, run
from phi35cfg.data import align, load_split, read_predictions


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--dataset', choices=DATASETS, default='vqarad')
    p.add_argument('--image-root', help='VQA-RAD image folder (required for vqarad)')
    p.add_argument('--data-root', default='/content/slake_data', help='SLAKE download folder')
    p.add_argument('--rag', required=True, help='retrieval file used by the evaluation')
    p.add_argument('--predictions', required=True, help='released baseline predictions')
    p.add_argument('-n', type=int, default=20)
    a = p.parse_args(argv)
    if a.dataset == 'vqarad' and not a.image_root:
        p.error('--image-root is required for vqarad')
    rows, images = load_split(a.dataset, 'test', a.image_root, a.data_root)
    records = json.loads(Path(a.rag).read_text(encoding='utf-8'))
    released = align(rows, read_predictions(a.predictions).values(), Path(a.predictions).name)
    engine = load()
    if engine.kb is None:
        sys.exit('set PHI35_KB: the check compares retrieval')

    same = {'caption': 0, 'highlights': 0, 'baseline': 0}
    n = min(a.n, len(rows))
    for r in rows[:n]:
        with Image.open(Path(images) / r['image']) as im:
            image = im.convert('RGB')
        hit = engine.retrieve(image, r['question'])
        out = run(image, r['question'], r['answer_type'], a.dataset)
        rec = records[r['idx']]
        same['caption'] += hit['caption'] == rec['top_k_captions'][0]
        same['highlights'] += hit['highlights'] == rec['highlights']
        same['baseline'] += (out['baseline_answer'].strip().lower()
                             == str(released[r['idx']]['prediction']).strip().lower())
        print(f'[{r["idx"]}] gated={out["gated"]} {out["baseline_answer"][:40]!r} / {out["cfg_answer"][:40]!r}')
    for name, count in same.items():
        print(f'same {name}: {count}/{n}')


if __name__ == '__main__':
    main()
