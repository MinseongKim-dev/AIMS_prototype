"""The evaluation knowledge base (PEIR + ROCO + train QA, union retrieval), saved for single questions.

common/build_rag_testjson.py writes retrieval results for the test sets only; this saves the knowledge
base itself, built with the same functions, so a live question is retrieved the same way.

Build once on a GPU:
  python -m demo.kb --peir-dir PEIR --vqarad-img IMAGES --out KB_DIR [--cache-dir OLD_OUT]
"""
import argparse
import io
import json
import os
from pathlib import Path

import numpy as np

from . import _paths
from common import build_rag_testjson as rag

ARRAYS, META = 'kb.npz', 'kb.json'


def save_kb(out_dir, kb, hl_index):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    np.savez(out / ARRAYS, mat=kb.mat, img_mat=kb.img_mat, has_img=kb.has_img)
    (out / META).write_text(json.dumps({'texts': kb.texts, 'src': kb.src, 'key': kb.key, 'hl_index': hl_index},
                                       ensure_ascii=False), encoding='utf-8')


def load_kb(kb_dir):
    """Return (KB, PEIR highlight index)."""
    root = Path(kb_dir)
    if not (root / ARRAYS).is_file() or not (root / META).is_file():
        raise FileNotFoundError(f'{root}: no {ARRAYS} / {META}. Build them with: python -m demo.kb --out ...')
    meta = json.loads((root / META).read_text(encoding='utf-8'))
    kb = rag.KB()
    kb.texts, kb.src, kb.key = meta['texts'], meta['src'], meta['key']
    with np.load(root / ARRAYS) as z:
        kb.mat, kb.img_mat, kb.has_img = z['mat'], z['img_mat'], z['has_img']
    if not len(kb.mat) == len(kb.img_mat) == len(kb.has_img) == len(kb.texts):
        raise ValueError(f'{root}: {ARRAYS} and {META} have different numbers of entries')
    return kb, meta['hl_index']


def retrieve(kb, hl_index, encoder, image, question):
    """Top-1 caption and highlights for one question, through the evaluation's rows_with_rag."""
    buf = io.BytesIO()
    image.save(buf, format='PNG')            # lossless: the encoder sees the same pixels
    buf.seek(0)
    q_img = encoder.images([buf])
    q_txt = encoder.text([question])
    row = rag.rows_with_rag([{'img_id': '', 'question': question}], {'': q_img[0]}, kb, hl_index,
                            qtxts=q_txt, mode='union')[0]
    s_img = np.where(kb.has_img, kb.img_mat @ q_img[0], kb.mat @ q_img[0])
    similarity = float(np.maximum(s_img, kb.mat @ q_txt[0]).max())
    return {'caption': row['top_k_captions'][0], 'source': row['top_k_sources'][0],
            'highlights': row['highlights'], 'similarity': similarity}


def build(a):
    """Same entries, order and features as build_rag_testjson.main with --kb peir,roco,trainqa."""
    enc = rag.Encoder()
    kb = rag.KB()
    cache = Path(a.cache_dir or a.out)
    cache.mkdir(parents=True, exist_ok=True)

    imgid2cap = json.loads(Path(a.peir_dir, 'PEIR_openai_imgid2caption.json').read_text(encoding='utf-8'))
    ids = sorted(imgid2cap, key=int)
    caps = [imgid2cap[i]['caption'] for i in ids]
    hl_index = rag.peir_highlight_index(
        json.loads(Path(a.peir_dir, 'PEIR_openai_match_keyword.json').read_text(encoding='utf-8')))
    peir = cache / 'peir_text_feats_ours.npy'
    if peir.is_file():
        feats = np.load(peir)
    else:
        feats = enc.text(caps)
        np.save(peir, feats)
    if len(feats) != len(ids):
        raise ValueError(f'{peir}: {len(feats)} features for {len(ids)} PEIR captions')
    kb.add(caps, 'peir', ids, feats)

    caps = rag.load_roco_captions('train')
    feats = rag.cached_text_feats(enc, caps, f'{cache}/roco_train_text_feats.npy', f'{cache}/roco_train_captions.json')
    kb.add(caps, 'roco', [None] * len(caps), feats)

    vqarad = rag.load_vqarad(a.vqarad_train)
    items = [(r['image_name'], os.path.join(a.vqarad_img, r['image_name']), r['question'], r['answer'])
             for r in vqarad]
    slake = rag.slake_split('train')                                     # downloads the images if missing
    items += [(r['img_name'], os.path.join('/content/slake_data/imgs', r['img_name']), r['question'], r['answer'])
              for r in slake]
    groups = rag.paper_trainqa_groups(items)
    texts = [t for _, _, t in groups]
    kb.add(texts, 'trainqa', [n for n, _, _ in groups], enc.text(texts), enc.images([p for _, p, _ in groups]))

    save_kb(a.out, kb.finalize(), hl_index)
    print(f'KB: {len(kb.texts)} entries ({len(groups)} train QA) -> {a.out}')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--peir-dir', required=True)
    p.add_argument('--vqarad-img', required=True, help='VQA-RAD image folder')
    p.add_argument('--vqarad-train', default=str(_paths.ROOT / 'data_common' / 'vqarad_img' / 'trainset.json'))
    p.add_argument('--out', required=True)
    p.add_argument('--cache-dir', help='folder with PEIR / ROCO text feature caches (default: --out)')
    build(p.parse_args(argv))


if __name__ == '__main__':
    main()
