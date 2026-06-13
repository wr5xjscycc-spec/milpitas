# Phase 3 — OC-2 brief: Local training pipeline (Apple Silicon MPS)

You are OC-2. Build the fine-tuning pipeline for EchoMind's custom model. Phase 2 is done and tagged.

**Goal:** Fine-tune a small (≤3B) open model on EchoMind curriculum + intervention data using PyTorch
LoRA on Apple Silicon MPS. Produce a working training script and a small synthetic dataset.

## Model choice

Use **TinyLlama/TinyLlama-1.1B-Chat-v1.0** (HuggingFace) — fits in Mac RAM, trains in minutes on MPS
with LoRA. Fallback: `microsoft/phi-2` (2.7B). Do NOT use 7B+ models — they are too slow on Mac.

## Stack

- `torch` with `device = torch.device("mps" if torch.backends.mps.is_available() else "cpu")`
- `transformers` (AutoModelForCausalLM, AutoTokenizer)
- `peft` (LoraConfig, get_peft_model) — LoRA rank=8, alpha=16, target_modules=["q_proj","v_proj"]
- `datasets` — to load the synthetic JSONL training file

## Training data

Create `echomind/train/data/curriculum_instructions.jsonl` — 50 synthetic instruction examples covering:
- Concept sequencing decisions (given a child profile + available nodes, recommend next concept)
- Intervention text (given engagement data, suggest a modality shift message for a child)
- Teacher summaries (given a session record, produce a brief teacher summary)
- Parent updates (given a session record, produce a brief parent-friendly update)

Format each line as:
```json
{"instruction": "...", "input": "...", "output": "..."}
```

The data is synthetic — write it by hand in the JSONL file. It does NOT need to call any DB.
~50 examples is enough to prove the training pipeline works.

## Files to create

```
echomind/train/__init__.py          (empty)
echomind/train/data/curriculum_instructions.jsonl   (50 examples)
echomind/train/train.py             (training script)
echomind/train/config.py            (TrainingConfig dataclass: model_name, lora_rank, epochs, batch_size, output_dir, data_path, device)
```

## train.py behaviour

1. Load `TrainingConfig` (defaults readable via CLI args with `argparse`).
2. Load tokenizer + base model (AutoTokenizer, AutoModelForCausalLM, `torch_dtype=torch.float16`).
3. Apply LoRA via PEFT.
4. Load JSONL dataset, tokenize with a simple prompt template:
   ```
   ### Instruction:\n{instruction}\n\n### Input:\n{input}\n\n### Response:\n{output}
   ```
5. Train with a standard PyTorch loop (or HuggingFace Trainer — your choice): 1–3 epochs.
6. Save with `model.save_pretrained(config.output_dir)` + `tokenizer.save_pretrained(config.output_dir)`.
7. Print per-epoch loss.

The script must run end-to-end on MPS without errors. A full training run is NOT required in CI
(OC-4's smoke test covers that); the script just has to be importable and runnable.

## Dependencies to add

Add to `pyproject.toml` under `[project.dependencies]` (or `[tool.uv.dev-dependencies]` if heavy):
```
torch>=2.2
transformers>=4.40
peft>=0.10
datasets>=2.18
accelerate>=0.28
```

## Finish

- `ruff format echomind/train/` and `ruff check echomind/train/`
- Verify: `python echomind/train/train.py --epochs 1 --batch_size 1` runs without error (it may be slow, let it complete at least one batch on MPS, then Ctrl-C is fine — the point is it starts)
- Commit ONLY `echomind/train/` and `pyproject.toml` as `phase3(OC-2): local training pipeline (MPS + LoRA)`
- Write `/tmp/echomind-result-w654251f463dbfc-2-p3.md` ending with `===DONE===`, including the
  exact output_dir path and any notes on MPS behaviour OC-3 needs to convert the checkpoint.
