"""run() switches adapter and gate per request, with a fake engine (CPU). Run: python demo/tests/test_run.py"""
import os

from _util import raises, run

import test_pipeline  # noqa: E402
from demo import run as run_module  # noqa: E402
from demo.datasets import Config  # noqa: E402


class Image:
    def convert(self, mode):
        return self


class Engine(test_pipeline.Engine):
    def __init__(self):
        super().__init__(entropy=2.0)
        self.configs = {'vqarad': Config('a-v', 1.0), 'slake': Config('a-s', 3.0)}
        self.used = []

    def use(self, dataset):
        self.used.append(dataset)


def _install():
    run_module._engine = Engine()
    return run_module._engine


def test_each_request_switches_adapter_and_threshold():
    engine = _install()
    a = run_module.run(Image(), 'Q?', dataset='slake')
    b = run_module.run(Image(), 'Q?', dataset='vqarad')
    assert engine.used == ['slake', 'vqarad']
    assert (a['dataset'], a['threshold'], a['gated']) == ('slake', 3.0, False)
    assert (b['dataset'], b['threshold'], b['gated']) == ('vqarad', 1.0, True)


def test_default_is_first_configured():
    engine = _install()
    assert run_module.run(Image(), 'Q?')['dataset'] == 'vqarad' and engine.used == ['vqarad']


def test_unknown_dataset_does_not_answer():
    engine = _install()
    with raises(ValueError, match='pathvqa'):
        run_module.run(Image(), 'Q?', dataset='pathvqa')
    assert engine.used == [] and engine.calls == []


def test_engine_loads_one_adapter_per_dataset_and_switches():
    from phi35cfg import model as model_lib

    class Model:
        def __init__(self):
            self.loaded, self.active = [], []

        def load_adapter(self, path, adapter_name):
            self.loaded.append((path, adapter_name))

        def set_adapter(self, name):
            self.active.append(name)

        def eval(self):
            pass

    model, bases = Model(), []
    saved = model_lib.load, model_lib.resolve_adapter, run_module.configured, os.environ.pop('PHI35_KB', None)
    model_lib.load = lambda base, adapter: bases.append(adapter) or (model, 'processor', {})
    model_lib.resolve_adapter = lambda path: path + '/resolved'
    run_module.configured = lambda env: {'vqarad': Config('a-v', 1.0), 'slake': Config('a-s', 3.0)}
    try:
        engine = run_module.Engine()
        engine.use('slake')
        engine.use('vqarad')
    finally:
        model_lib.load, model_lib.resolve_adapter, run_module.configured = saved[:3]
        if saved[3] is not None:
            os.environ['PHI35_KB'] = saved[3]
    assert bases == ['a-v'] and model.loaded == [('a-s/resolved', 'slake')] * 2
    assert model.active == ['slake', 'default']


if __name__ == '__main__':
    run(globals())
