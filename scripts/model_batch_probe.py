import time

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL = "Qwen/Qwen2.5-0.5B-Instruct"
torch.set_num_threads(4)
tok = AutoTokenizer.from_pretrained(MODEL, local_files_only=True)
tok.padding_side = "left"
if tok.pad_token is None:
    tok.pad_token = tok.eos_token
model = AutoModelForCausalLM.from_pretrained(
    MODEL, dtype=torch.float32, local_files_only=True
)
model.eval()

prompts = []
for i in range(8):
    messages = [
        {"role": "system", "content": "You output only compact JSON."},
        {"role": "user", "content": f'Return a JSON array with the single string "a{i}".'},
    ]
    prompts.append(
        tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    )
inputs = tok(prompts, return_tensors="pt", padding=True)
for ntok in (16, 32):
    t0 = time.time()
    with torch.no_grad():
        out = model.generate(
            **inputs, max_new_tokens=ntok, do_sample=False, pad_token_id=tok.eos_token_id
        )
    dt = time.time() - t0
    print(f"batch=8 tokens={ntok} time={dt:.2f}s ({dt/8:.2f}s/prompt)")
print(tok.batch_decode(out[:, inputs["input_ids"].shape[1]:], skip_special_tokens=True)[:3])
