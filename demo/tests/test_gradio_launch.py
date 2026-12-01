"""The real Gradio page must load with the installed web packages (no model).

Needs gradio (demo/requirements.txt); skipped without it. Run: python demo/tests/test_gradio_launch.py
"""
import os
import urllib.request

from _util import run

try:
    import gradio  # noqa: F401
except ImportError as e:
    print(f'skipped: {e}')
    raise SystemExit(0)

os.environ.update(PHI35_ADAPTER='/x/adapter', ENTROPY_THRESHOLD='1', GRADIO_ANALYTICS_ENABLED='False',
                  NO_PROXY='localhost,127.0.0.1')

from demo.gradio_app import build_app  # noqa: E402


def test_page_and_config_load():
    app = build_app()
    try:
        _, url, _ = app.launch(share=False, prevent_thread_lock=True)
        for path in ('', 'config', 'info'):
            with urllib.request.urlopen(url + path, timeout=30) as response:
                assert response.status == 200, path
    finally:
        app.close()


if __name__ == '__main__':
    run(globals())
