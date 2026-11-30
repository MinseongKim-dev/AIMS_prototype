"""Gradio interface for Colab.

Usage:
  !git clone https://github.com/MinseongKim-dev/aims_basement
  !python aims_basement/tools/fetch_author_assets.py
  !pip install -r aims_basement/phi35/requirements.txt
  !pip install -r body-aligner/demo/requirements.txt

  import os
  os.environ['AIMS_BASEMENT'] = '/content/aims_basement'
  os.environ['PHI35_KB'] = '/content/aims_basement/kb_out'   # after build
  # optional: os.environ['PHI35_ADAPTER'] = '/content/drive/MyDrive/expert_cfg/phi35-vqarad-e10-s42-v1'

  %run body-aligner/demo/gradio_app.py
"""
import os
import sys

_AIMS = os.environ.get('AIMS_BASEMENT', '')
if _AIMS:
    sys.path.insert(0, os.path.join(_AIMS, 'phi35'))
    sys.path.insert(0, os.path.join(_AIMS, 'phi3'))

import gradio as gr

from demo.run import ENTROPY_THRESHOLD, run


def predict(image, question):
    if image is None:
        return '', '', '', '', ''
    result = run(image, question)
    entropy = result['uncertainty_score']
    if entropy is None:
        badge = '—'
    elif entropy >= ENTROPY_THRESHOLD:
        badge = f'불확실 (H={entropy:.2f})'
    else:
        badge = f'확실 (H={entropy:.2f})'

    evidence = ''
    if result['gated'] and result['retrieved_evidence']:
        ev = result['retrieved_evidence']
        evidence = f"{ev['caption']}  (유사도 {ev['similarity']:.2f})"

    return (
        result['baseline_answer'],
        result['rag_answer'],
        result['cfg_answer'],
        badge,
        evidence,
    )


with gr.Blocks(title='AIMS VQA Demo') as demo:
    gr.Markdown('## AIMS VQA Demo\nBaseline · w-RAG · Expert-CFG 비교')
    with gr.Row():
        image_in = gr.Image(type='pil', label='의료 영상')
        with gr.Column():
            question_in = gr.Textbox(label='질문', placeholder='Is there opacity in the left lower lobe?')
            run_btn = gr.Button('분석')
    with gr.Row():
        base_out = gr.Textbox(label='Baseline', interactive=False)
        rag_out = gr.Textbox(label='w-RAG', interactive=False)
        cfg_out = gr.Textbox(label='Expert-CFG', interactive=False)
    badge_out = gr.Textbox(label='신뢰도', interactive=False)
    evidence_out = gr.Textbox(label='근거 (검색된 유사 케이스)', interactive=False)

    run_btn.click(predict, [image_in, question_in],
                  [base_out, rag_out, cfg_out, badge_out, evidence_out])

if __name__ == '__main__':
    demo.launch(share=True)
