"""Gradio interface for Colab (see demo/README.md).

  from demo.gradio_app import launch
  launch()
"""
import gradio as gr

from .run import run

AUTO = '자동'


def predict(image, question, answer_type):
    if image is None or not (question or '').strip():
        raise gr.Error('영상과 질문을 모두 입력하세요.')
    r = run(image, question.strip(), None if answer_type == AUTO else answer_type)
    entropy = r['uncertainty_score']
    state = '불확실' if r['gated'] else '확실'
    badge = '—' if entropy is None else f'{state} (H={entropy:.3f}, 기준 {r["threshold"]:.3f})'
    evidence = ''
    if r['retrieved_evidence']:
        ev = r['retrieved_evidence']
        evidence = (f"[{ev['source']}, 유사도 {ev['similarity']:.2f}] {ev['caption']}\n\n"
                    f"강조 ({r['answer_type']}): {'; '.join(r['highlights']) or '없음'}")
    return r['baseline_answer'], r['rag_answer'], r['cfg_answer'], badge, evidence, r['note']


def build_app():
    with gr.Blocks(title='AIMS VQA Demo') as app:
        gr.Markdown('## AIMS VQA Demo\nBaseline · w/ RAG · Expert-CFG 비교 (연구용, 진단에 쓰지 않습니다)')
        with gr.Row():
            image_in = gr.Image(type='pil', label='의료 영상')
            with gr.Column():
                question_in = gr.Textbox(label='질문 (영어)', placeholder='Is there opacity in the left lower lobe?')
                type_in = gr.Radio([AUTO, 'CLOSED', 'OPEN'], value=AUTO, label='질문 유형')
                button = gr.Button('분석')
        with gr.Row():
            outputs = [gr.Textbox(label=name, interactive=False) for name in ('Baseline', 'w/ RAG', 'Expert-CFG')]
        outputs += [gr.Textbox(label='불확실성', interactive=False),
                    gr.Textbox(label='근거 (검색 결과)', interactive=False),
                    gr.Textbox(label='참고', interactive=False)]
        button.click(predict, [image_in, question_in, type_in], outputs)
    return app


def launch(share=True):
    """share=True makes a public URL: do not upload images that identify a patient."""
    build_app().launch(share=share, debug=False)


if __name__ == '__main__':
    launch()
