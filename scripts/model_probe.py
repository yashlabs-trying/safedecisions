import os
import time

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL = "Qwen/Qwen2.5-0.5B-Instruct"
torch.set_num_threads(4)

t0 = time.time()
tok = AutoTokenizer.from_pretrained(MODEL, local_files_only=True)
model = AutoModelForCausalLM.from_pretrained(
    MODEL, torch_dtype=torch.float32, local_files_only=True
)
model.eval()
print(f"load_s={time.time()-t0:.2f}")

messages = [
    {"role": "system", "content": "You output only compact JSON."},
    {"role": "user", "content": 'Return ["ok"] as a JSON array.'},
]
text = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
inputs = tok(text, return_tensors="pt")
for i in range(2):
    t0 = time.time()
    with torch.no_grad():
        out = model.generate(
            **inputs, max_new_tokens=24, do_sample=False, pad_token_id=tok.eos_token_id
        )
    dt = time.time() - t0
    gen = out[0, inputs["input_ids"].shape[1]:]
    print(f"gen{i}_s={dt:.2f} prompt_toks={inputs['input_ids'].shape[1]} out_toks={len(gen)}")
    print(tok.decode(gen, skip_special_tokens=True))
