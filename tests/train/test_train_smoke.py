from __future__ import annotations

from pathlib import Path

import pytest


class TestTrainingConfig:
    def test_training_config_importable(self) -> None:
        from echomind.train.config import TrainingConfig

        config = TrainingConfig()
        assert hasattr(config, "data_path")
        assert hasattr(config, "model_name")
        assert hasattr(config, "output_dir")
        assert hasattr(config, "learning_rate")
        assert hasattr(config, "batch_size")
        assert hasattr(config, "lora_rank")
        assert hasattr(config, "num_epochs")
        assert hasattr(config, "device")

    def test_train_module_importable(self) -> None:
        pytest.importorskip("torch")
        import echomind.train.train  # noqa: F811

    def test_mps_available(self) -> None:
        pytest.importorskip("torch")
        import torch

        torch.backends.mps.is_available()

    def test_data_file_exists_and_has_lines(self) -> None:
        from echomind.train.config import TrainingConfig

        config = TrainingConfig()
        path = Path(config.data_path)
        assert path.exists(), f"Data file not found: {path}"
        lines = path.read_text().strip().splitlines()
        assert len(lines) >= 10


@pytest.mark.integration
class TestTrainingForwardPass:
    def test_single_batch_forward_pass(self) -> None:
        torch = pytest.importorskip("torch")
        from echomind.train.config import TrainingConfig
        from echomind.train.train import load_model, load_data

        config = TrainingConfig()
        config.device = "cpu"
        model, tokenizer = load_model(config)
        dataset = load_data(config, tokenizer)
        inputs = {k: v.to("cpu") if isinstance(v, torch.Tensor) else v for k, v in next(iter(dataset)).items()}
        outputs = model(**inputs)
        loss = outputs.loss
        assert loss is not None
        assert loss.item() > 0
