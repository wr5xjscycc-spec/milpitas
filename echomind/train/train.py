import argparse
import json
import logging
import math
from pathlib import Path

import torch
from datasets import Dataset
from peft import LoraConfig, get_peft_model
from torch.utils.data import DataLoader
from tqdm import tqdm
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    default_data_collator,
    get_scheduler,
)

from echomind.train.config import TrainingConfig

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

PROMPT_TEMPLATE = (
    "### Instruction:\n{instruction}\n\n### Input:\n{input}\n\n### Response:\n{output}"
)


def build_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="EchoMind LoRA fine-tuning")
    parser.add_argument("--model_name", default=None)
    parser.add_argument("--epochs", type=int, default=None)
    parser.add_argument("--batch_size", type=int, default=None)
    parser.add_argument("--lr", type=float, default=None)
    parser.add_argument("--lora_rank", type=int, default=None)
    parser.add_argument("--output_dir", default=None)
    parser.add_argument("--data_path", default=None)
    parser.add_argument("--max_train_samples", type=int, default=None)
    parser.add_argument("--max_length", type=int, default=None)
    return parser.parse_args()


def build_config(args: argparse.Namespace) -> TrainingConfig:
    cfg = TrainingConfig()
    if args.model_name is not None:
        cfg.model_name = args.model_name
    if args.epochs is not None:
        cfg.num_epochs = args.epochs
    if args.batch_size is not None:
        cfg.batch_size = args.batch_size
    if args.lr is not None:
        cfg.learning_rate = args.lr
    if args.lora_rank is not None:
        cfg.lora_rank = args.lora_rank
    if args.output_dir is not None:
        cfg.output_dir = args.output_dir
    if args.data_path is not None:
        cfg.data_path = args.data_path
    if args.max_train_samples is not None:
        cfg.max_train_samples = args.max_train_samples
    if args.max_length is not None:
        cfg.max_length = args.max_length

    if not cfg.device:
        cfg.device = "mps" if torch.backends.mps.is_available() else "cpu"
    return cfg


def load_model(cfg: TrainingConfig) -> tuple:
    device = torch.device(cfg.device or ("mps" if torch.backends.mps.is_available() else "cpu"))
    tokenizer = AutoTokenizer.from_pretrained(cfg.model_name)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        cfg.model_name,
        torch_dtype=torch.float16,
        low_cpu_mem_usage=True,
    )
    model.to(device)
    model.train()
    lora_config = LoraConfig(
        r=cfg.lora_rank,
        lora_alpha=cfg.lora_alpha,
        target_modules=list(cfg.target_modules),
        lora_dropout=0.1,
        bias="none",
        task_type="CAUSAL_LM",
    )
    return get_peft_model(model, lora_config), tokenizer


def load_data(cfg: TrainingConfig, tokenizer: AutoTokenizer) -> DataLoader:
    records = load_jsonl(cfg.data_path, cfg.max_train_samples)
    dataset = Dataset.from_list(records)
    tokenized = dataset.map(
        lambda b: tokenize_fn(b, tokenizer, cfg.max_length),
        batched=True,
        remove_columns=dataset.column_names,
    )
    return DataLoader(
        tokenized,
        batch_size=cfg.batch_size,
        shuffle=True,
        collate_fn=default_data_collator,
    )


def load_jsonl(path: str, max_samples: int | None = None) -> list[dict]:
    records = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    if max_samples is not None:
        records = records[:max_samples]
    return records


def tokenize_fn(batch: dict, tokenizer: AutoTokenizer, max_length: int) -> dict:
    texts = [
        PROMPT_TEMPLATE.format(instruction=inst, input=inp, output=out)
        for inst, inp, out in zip(batch["instruction"], batch["input"], batch["output"])
    ]
    enc = tokenizer(texts, truncation=True, max_length=max_length, padding="max_length")
    enc["labels"] = enc["input_ids"].copy()
    return enc


def main() -> None:
    args = build_args()
    cfg = build_config(args)
    logger.info("Config: %s", cfg)

    device = torch.device(cfg.device)
    logger.info("Using device: %s", device)

    logger.info("Loading tokenizer: %s", cfg.model_name)
    tokenizer = AutoTokenizer.from_pretrained(cfg.model_name)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    logger.info("Loading model: %s", cfg.model_name)
    model = AutoModelForCausalLM.from_pretrained(
        cfg.model_name,
        torch_dtype=torch.float16,
        low_cpu_mem_usage=True,
    )
    model.to(device)
    model.train()

    lora_config = LoraConfig(
        r=cfg.lora_rank,
        lora_alpha=cfg.lora_alpha,
        target_modules=list(cfg.target_modules),
        lora_dropout=0.1,
        bias="none",
        task_type="CAUSAL_LM",
    )
    model = get_peft_model(model, lora_config)
    model.print_trainable_parameters()

    logger.info("Loading dataset: %s", cfg.data_path)
    records = load_jsonl(cfg.data_path, cfg.max_train_samples)
    logger.info("Loaded %d training examples", len(records))

    dataset = Dataset.from_list(records)
    tokenized = dataset.map(
        lambda b: tokenize_fn(b, tokenizer, cfg.max_length),
        batched=True,
        remove_columns=dataset.column_names,
    )

    dataloader = DataLoader(
        tokenized,
        batch_size=cfg.batch_size,
        shuffle=True,
        collate_fn=default_data_collator,
    )

    optimizer = torch.optim.AdamW(model.parameters(), lr=cfg.learning_rate)
    num_update_steps_per_epoch = math.ceil(len(dataloader) / cfg.grad_accum_steps)
    num_training_steps = cfg.num_epochs * num_update_steps_per_epoch
    lr_scheduler = get_scheduler(
        name="linear",
        optimizer=optimizer,
        num_warmup_steps=0,
        num_training_steps=num_training_steps,
    )

    logger.info("Starting training for %d epoch(s)", cfg.num_epochs)
    for epoch in range(cfg.num_epochs):
        total_loss = 0.0
        steps = 0
        progress = tqdm(dataloader, desc=f"Epoch {epoch + 1}/{cfg.num_epochs}")
        for step, batch in enumerate(progress):
            batch = {k: v.to(device) for k, v in batch.items()}
            outputs = model(**batch)
            loss = outputs.loss / cfg.grad_accum_steps
            loss.backward()

            if (step + 1) % cfg.grad_accum_steps == 0:
                torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
                optimizer.step()
                lr_scheduler.step()
                optimizer.zero_grad()

            total_loss += loss.item() * cfg.grad_accum_steps
            steps += 1
            progress.set_postfix(loss=loss.item() * cfg.grad_accum_steps)

        avg_loss = total_loss / steps if steps else 0.0
        logger.info("Epoch %d complete — average loss: %.4f", epoch + 1, avg_loss)

    output_dir = Path(cfg.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    logger.info("Saving model to %s", output_dir)
    model.save_pretrained(str(output_dir))
    tokenizer.save_pretrained(str(output_dir))
    logger.info("Done — checkpoint saved to %s", output_dir)


if __name__ == "__main__":
    main()
