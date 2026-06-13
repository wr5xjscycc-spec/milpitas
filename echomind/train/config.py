from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class TrainingConfig:
    model_name: str = "TinyLlama/TinyLlama-1.1B-Chat-v1.0"
    lora_rank: int = 8
    lora_alpha: int = 16
    target_modules: tuple[str, ...] = field(
        default_factory=lambda: ("q_proj", "v_proj")
    )
    num_epochs: int = 2
    batch_size: int = 4
    grad_accum_steps: int = 2
    learning_rate: float = 2e-4
    max_length: int = 512
    output_dir: str = str(
        Path(__file__).resolve().parent.parent.parent / "checkpoints" / "tinyllama-lora"
    )
    data_path: str = str(
        Path(__file__).resolve().parent / "data" / "curriculum_instructions.jsonl"
    )
    device: str = ""
    max_train_samples: int | None = None
