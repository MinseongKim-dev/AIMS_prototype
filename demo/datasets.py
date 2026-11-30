"""Which datasets the demo can answer for: one LoRA adapter and one entropy gate each. No model needed.

  PHI35_ADAPTER_VQARAD / PHI35_ENTROPY_VQARAD
  PHI35_ADAPTER_SLAKE  / PHI35_ENTROPY_SLAKE

The older PHI35_ADAPTER with PHI35_ENTROPY or ENTROPY_THRESHOLD still means VQA-RAD; the suffixed
variables win when both are set.
"""
import os
from typing import Mapping, NamedTuple

from .pipeline import threshold_from_entropy

DATASETS = ('vqarad', 'slake')
LABELS = {'vqarad': 'VQA-RAD', 'slake': 'SLAKE'}


class Config(NamedTuple):
    adapter: str
    threshold: float


def _config(env, name):
    suffix = name.upper()
    adapter_var, entropy_var = f'PHI35_ADAPTER_{suffix}', f'PHI35_ENTROPY_{suffix}'
    adapter, entropy, explicit = env.get(adapter_var), env.get(entropy_var), None
    if name == 'vqarad' and not (adapter and entropy):
        if not adapter:
            adapter = env.get('PHI35_ADAPTER')
        if not entropy:
            explicit = env.get('ENTROPY_THRESHOLD')
            entropy = env.get('PHI35_ENTROPY')
    if not adapter and not entropy and not explicit:
        return None
    if not adapter:
        raise RuntimeError(f'set {adapter_var} to the downstream LoRA folder')
    if explicit:
        return Config(adapter, float(explicit))
    if not entropy:
        raise RuntimeError(f'set {entropy_var} (entropy.json of this adapter)')
    return Config(adapter, threshold_from_entropy(entropy, os.path.basename(os.path.normpath(adapter))))


def configured(env: Mapping[str, str]) -> dict:
    """{dataset: Config} for the datasets set up in env, in DATASETS order. Fails on half a setting."""
    found = {name: config for name in DATASETS if (config := _config(env, name))}
    if not found:
        raise RuntimeError('set PHI35_ADAPTER_VQARAD / PHI35_ENTROPY_VQARAD (and / or the _SLAKE pair)')
    return found


def resolve(dataset, configs: dict) -> str:
    """The requested dataset, or the first configured one when none is requested."""
    if not dataset:
        return next(iter(configs))
    if dataset not in configs:
        raise ValueError(f'dataset {dataset!r} is not set up; available: {", ".join(configs)}')
    return dataset
