"""Check what the server needs before it starts, and say plainly what is missing.

  python -m demo.preflight [--no-gpu] [--skip-hash]        # exit code 1 when something is wrong

Looks at the same environment variables as demo/run.py: for every configured dataset the adapter folder
(files, and the sha256 of its release in the team repository's manifest), the entropy.json that sets the gate,
and the knowledge base; also the GPU memory and whether a server token is set.
"""
import argparse
import importlib.util
import os
import sys
from pathlib import Path
from typing import List, NamedTuple, Optional

from . import _paths
from .datasets import DATASETS, LABELS, _config

MIN_VRAM_GIB = 20          # the 16 GB T4 ran out of memory in CFG generation; an L4 / A10 reports about 22 GiB
ADAPTER_FILES = ('adapter_config.json', 'adapter_model.safetensors')


class Report(NamedTuple):
    errors: List[str]
    warnings: List[str]
    notes: List[str]


def _release_manifest():
    spec = importlib.util.spec_from_file_location('release_manifest', _paths.ROOT / 'tools' / 'release_manifest.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _check_gpu(env, report):
    try:
        import torch
    except ImportError:
        report.errors.append('torch 가 설치되어 있지 않습니다')
        return
    if not torch.cuda.is_available():
        report.errors.append('GPU 를 찾지 못했습니다. NVIDIA 드라이버, NVIDIA Container Toolkit, compose 의 GPU 설정을 확인하세요')
        return
    props = torch.cuda.get_device_properties(0)
    gib = props.total_memory / 2 ** 30
    text = f'GPU {props.name}, 메모리 {gib:.1f} GiB'
    if gib >= MIN_VRAM_GIB:
        report.notes.append(text)
    elif env.get('AIMS_ALLOW_SMALL_GPU') == '1':
        report.warnings.append(f'{text}: {MIN_VRAM_GIB} GiB 미만이라 CFG 생성에서 메모리가 부족할 수 있습니다')
    else:
        report.errors.append(f'{text}: {MIN_VRAM_GIB} GiB 이상이 필요합니다 (T4 16GB 는 CFG 생성에서 메모리가 부족했습니다). '
                             '그래도 시도하려면 AIMS_ALLOW_SMALL_GPU=1')


def _check_adapter(label, adapter, manifest, report, hash_files):
    folder = Path(adapter)
    if not folder.is_dir():
        report.warnings.append(f'{label}: 어댑터 {adapter} 는 로컬 폴더가 아니라 파일 검사를 건너뜁니다')
        return
    missing = [name for name in ADAPTER_FILES if not (folder / name).is_file()]
    if missing:
        report.errors.append(f'{label}: 어댑터 폴더 {folder} 에 {", ".join(missing)} 가 없습니다')
        return
    if not hash_files:
        return
    release = folder.name
    entry = manifest.load().get(release)
    if entry is None:
        report.warnings.append(f'{label}: {release} 는 매니페스트에 없어 해시를 검증하지 않았습니다')
        return
    got = manifest.hash_folder(folder)
    want = entry['files']
    bad = sorted(k for k in want if k not in got) + sorted(k for k in want if k in got and want[k] != got[k])
    if bad:
        report.errors.append(f'{label}: {release} 가 매니페스트와 다릅니다 ({", ".join(bad)}). 다시 복사하세요')
    else:
        report.notes.append(f'{label}: {release} 해시 검증 통과')


def check(env=None, *, gpu: bool = True, hash_files: bool = True) -> Report:
    env = os.environ if env is None else env
    report = Report([], [], [])
    if gpu:
        _check_gpu(env, report)

    manifest = _release_manifest() if hash_files else None
    configured = []
    for name in DATASETS:
        label = LABELS[name]
        try:
            config = _config(env, name)
        except FileNotFoundError as e:
            report.errors.append(f'{label}: 파일이 없습니다 ({e.filename or e})')
            continue
        except (RuntimeError, ValueError, KeyError, OSError) as e:
            report.errors.append(f'{label}: {e}')
            continue
        if config is None:
            continue
        configured.append(name)
        report.notes.append(f'{label}: 어댑터 {Path(config.adapter).name}, 기준 τ = {config.threshold:.3f}')
        _check_adapter(label, config.adapter, manifest, report, hash_files)
    if not configured and not report.errors:
        report.errors.append('데이터셋이 하나도 설정되지 않았습니다 (PHI35_ADAPTER_VQARAD / PHI35_ENTROPY_VQARAD, 또는 _SLAKE 짝)')

    kb = env.get('PHI35_KB')
    if not kb:
        report.errors.append('PHI35_KB 가 설정되지 않았습니다. 검색 지식베이스 없이는 RAG · Expert-CFG 가 실행되지 않습니다')
    else:
        absent = [f for f in ('kb.npz', 'kb.json') if not (Path(kb) / f).is_file()]
        if absent:
            report.errors.append(f'지식베이스 폴더 {kb} 에 {", ".join(absent)} 가 없습니다 (python -m demo.kb 로 만든 폴더를 복사하세요)')
        else:
            report.notes.append(f'지식베이스: {kb}')

    if not env.get('AIMS_API_TOKEN'):
        report.warnings.append('AIMS_API_TOKEN 이 없어 서버가 누구에게나 열려 있습니다. 공개 주소에 연결하기 전에 반드시 설정하세요')
    return report


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--no-gpu', action='store_true', help='skip the GPU check')
    p.add_argument('--skip-hash', action='store_true', help='skip the adapter sha256 check')
    a = p.parse_args(argv)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    report = check(gpu=not a.no_gpu, hash_files=not a.skip_hash)
    for line in report.notes:
        print(f'  ✓ {line}')
    for line in report.warnings:
        print(f'  ⚠ {line}')
    for line in report.errors:
        print(f'  ✗ {line}')
    if report.errors:
        print(f'시작 점검 실패: {len(report.errors)}개 문제')
        return 1
    print('시작 점검 통과')
    return 0


if __name__ == '__main__':
    sys.exit(main())
