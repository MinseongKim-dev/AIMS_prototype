"""The test questions of the two datasets, in the row format of the team's retrieval builder, and small shared helpers."""
import hashlib
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from demo import _paths  # noqa: E402,F401  (puts the team repository, phi35cfg and common on sys.path)

DATASETS = ('vqarad', 'slake')
LABELS = {'vqarad': 'VQA-RAD', 'slake': 'SLAKE'}
DEFAULT_SLAKE_ROOT = '/content/slake_data'
N_TEST = {'vqarad': 451, 'slake': 1061}


def add_dataset_args(parser, required=True):
    parser.add_argument('--dataset', choices=DATASETS, required=required)
    parser.add_argument('--slake-root', default=DEFAULT_SLAKE_ROOT, help='SLAKE download folder (imgs/ inside)')


def test_rows(dataset, slake_root=DEFAULT_SLAKE_ROOT):
    """[{'img_id', 'question', 'answer', 'answer_type', 'organ'}] in test-file order (the order of the retrieval files)."""
    from common import build_rag_testjson as rag
    if dataset == 'vqarad':
        return rag.vqarad_test_rows(str(_paths.ROOT / 'data_common' / 'vqarad_img' / 'testset.json'))
    rows = [r for r in rag.slake_split('test', slake_root)]
    if len(rows) != N_TEST['slake']:
        raise ValueError(f'slake test: {len(rows)} questions, expected {N_TEST["slake"]}')
    return [{'img_id': r['img_name'], 'question': r['question'], 'answer': str(r['answer']),
             'answer_type': str(r['answer_type']).upper(), 'organ': str(r.get('location', ''))} for r in rows]


def load_questions(dataset, slake_root=DEFAULT_SLAKE_ROOT):
    return [r['question'] for r in test_rows(dataset, slake_root)]


def image_dir(dataset, image_root, slake_root=DEFAULT_SLAKE_ROOT):
    return image_root if dataset == 'vqarad' else f'{slake_root}/imgs'


def sha256_file(path, block=1 << 20):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(block), b''):
            h.update(chunk)
    return h.hexdigest()
