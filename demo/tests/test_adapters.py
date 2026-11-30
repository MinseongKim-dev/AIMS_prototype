"""A second adapter must load with the same weights as when it is loaded alone (CPU, real peft).

Needs torch, transformers and peft; skipped without them. Run: python demo/tests/test_adapters.py
"""
import tempfile

from _util import run

try:
    import torch
    from peft import LoraConfig, PeftModel, get_peft_model
    from transformers import LlamaConfig, LlamaForCausalLM
except ImportError as e:
    print(f'skipped: {e}')
    raise SystemExit(0)

from demo.run import load_extra_adapter  # noqa: E402


def _base():
    torch.manual_seed(0)
    config = LlamaConfig(vocab_size=32, hidden_size=16, intermediate_size=32, num_hidden_layers=1,
                         num_attention_heads=2, num_key_value_heads=2)
    return LlamaForCausalLM(config).to(torch.bfloat16).eval()


def _save_adapter(folder, seed):
    model = get_peft_model(_base(), LoraConfig(r=4, target_modules=['q_proj', 'v_proj'], init_lora_weights=False))
    torch.manual_seed(seed)
    with torch.no_grad():
        for name, p in model.named_parameters():
            if 'lora_' in name:
                p.data = (torch.randn(p.shape) * 0.1).float()       # full precision, as released
    model.save_pretrained(folder)


def _logits(model):
    with torch.no_grad():
        return model(torch.tensor([[1, 2, 3, 4]])).logits


def test_second_adapter_matches_loading_it_alone():
    with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
        _save_adapter(a, 1)
        _save_adapter(b, 2)
        alone = _logits(PeftModel.from_pretrained(_base(), b).eval())
        both = PeftModel.from_pretrained(_base(), a)
        load_extra_adapter(both, b, 'second')
        both.eval()
        both.set_adapter('second')
        assert torch.equal(_logits(both), alone), float((_logits(both) - alone).abs().max())


if __name__ == '__main__':
    run(globals())
