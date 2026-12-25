"""Train one classifier and keep the epoch with the best validation macro-F1.

Run from the project root:
    python -m models.classifier.train --arch resnet18 --seed 42

Results go to runs/classifier/<arch>_seed<seed>/. The test set is never loaded here.
"""

import argparse
import copy
import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from torch import nn

from backend.services.preprocessing import normalise
from models.classifier.data import augment, load_split
from models.classifier.model import (
    ARCHITECTURES,
    CLASS_NAMES,
    build_model,
    get_head,
    save_checkpoint,
)
from models.common import RAW_DIR, ROOT, SPLIT_DIR, load_progress, save_progress, set_seed

RUNS_DIR = ROOT / "runs" / "classifier"


@dataclass
class Config:
    """Every setting that affects the result. Saved with each run."""

    arch: str = "resnet18"
    seed: int = 42
    batch_size: int = 32
    head_epochs: int = 3  # train only the new layer first
    max_epochs: int = 40
    patience: int = 8  # stop after this many epochs without improvement
    head_lr: float = 1e-3
    fine_tune_lr: float = 1e-4
    weight_decay: float = 1e-4
    pretrained: bool = True


@torch.inference_mode()
def predict(model: nn.Module, images: torch.Tensor, device: torch.device) -> torch.Tensor:
    """Return softmax probabilities on the CPU, shape (N, 4)."""
    model.eval()
    batches = [model(normalise(batch.to(device))).softmax(dim=1) for batch in images.split(64)]
    return torch.cat(batches).cpu()


def train_one_epoch(
    model: nn.Module,
    images: torch.Tensor,
    labels: torch.Tensor,
    optimizer: torch.optim.Optimizer,
    config: Config,
    generator: torch.Generator,
    head_only: bool,
) -> float:
    """One pass over the training images. Returns the mean loss."""
    device = next(model.parameters()).device
    model.train()
    if head_only:
        # Keep the pretrained part exactly as it is, including its batch-norm statistics.
        model.eval()
        get_head(model).train()

    total = 0.0
    order = torch.randperm(len(images), generator=generator)
    for index in order.split(config.batch_size):
        if len(index) < 2:  # batch norm needs at least two images
            continue
        batch = augment(images[index].to(device), generator)
        target = labels[index].to(device)
        loss = nn.functional.cross_entropy(model(normalise(batch)), target)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()
        total += loss.item() * len(index)
    return total / len(images)


def make_optimizer(model: nn.Module, config: Config, head_only: bool) -> torch.optim.Optimizer:
    for parameter in model.parameters():
        parameter.requires_grad = not head_only
    for parameter in get_head(model).parameters():
        parameter.requires_grad = True
    trainable = [p for p in model.parameters() if p.requires_grad]
    learning_rate = config.head_lr if head_only else config.fine_tune_lr
    return torch.optim.Adam(trainable, lr=learning_rate, weight_decay=config.weight_decay)


def start_stage(model: nn.Module, config: Config, epoch: int) -> tuple:
    """Return the optimizer and learning rate scheduler for the stage this epoch belongs to."""
    optimizer = make_optimizer(model, config, head_only=epoch <= config.head_epochs)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode="max", factor=0.3, patience=3
    )
    return optimizer, scheduler


def save_validation_report(
    folder: Path, probabilities: torch.Tensor, labels: torch.Tensor, image_ids: list[str]
) -> dict:
    """Save per-class scores, the confusion matrix and every validation prediction."""
    classes = range(len(CLASS_NAMES))
    truth, predicted = labels.numpy(), probabilities.argmax(dim=1).numpy()
    report = classification_report(
        truth,
        predicted,
        labels=classes,
        target_names=CLASS_NAMES,
        output_dict=True,
        zero_division=0,
    )
    matrix = confusion_matrix(truth, predicted, labels=classes)
    pd.DataFrame(matrix, index=CLASS_NAMES, columns=CLASS_NAMES).to_csv(
        folder / "val_confusion_matrix.csv", index_label="true"
    )
    top_two = probabilities.topk(2, dim=1).values
    table = pd.DataFrame(probabilities.numpy(), columns=[f"p_{name}" for name in CLASS_NAMES])
    table.insert(0, "image_id", image_ids)
    table.insert(1, "true", [CLASS_NAMES[i] for i in truth])
    table.insert(2, "predicted", [CLASS_NAMES[i] for i in predicted])
    # A small margin means the model could hardly choose between its top two classes.
    table["margin"] = (top_two[:, 0] - top_two[:, 1]).numpy()
    table.sort_values("margin").to_csv(folder / "val_predictions.csv", index=False)
    return {
        "macro": {key: report["macro avg"][key] for key in ("precision", "recall", "f1-score")},
        "per_class": {
            name: {key: report[name][key] for key in ("precision", "recall", "f1-score")}
            for name in CLASS_NAMES
        },
        "confusion_matrix": matrix.tolist(),
    }


def train(
    config: Config,
    runs_dir: Path = RUNS_DIR,
    split_dir: Path = SPLIT_DIR,
    raw_dir: Path = RAW_DIR,
    training_data: tuple[torch.Tensor, torch.Tensor] | None = None,
) -> dict:
    """Train on the training split, or on `training_data` (uint8 images and labels) if given."""
    started = time.perf_counter()
    set_seed(config.seed)
    generator = torch.Generator().manual_seed(config.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    folder = runs_dir / f"{config.arch}_seed{config.seed}"
    folder.mkdir(parents=True, exist_ok=True)
    # Removed first, so a stopped run can never look finished.
    (folder / "result.json").unlink(missing_ok=True)

    train_images, train_labels = training_data or load_split("train", split_dir, raw_dir)[:2]
    val_images, val_labels, val_ids = load_split("val", split_dir, raw_dir)
    print(f"{config.arch} seed {config.seed} on {device}: {len(train_images)} training images")

    model = build_model(config.arch, config.pretrained).to(device)
    best = {"f1": -1.0, "epoch": 0, "state": None}
    history = []
    optimizer = scheduler = None
    seconds_before, finished = 0.0, False

    progress_file = folder / "progress.pt"
    saved = load_progress(progress_file, asdict(config))
    if saved:
        model.load_state_dict(saved["model"])
        optimizer, scheduler = start_stage(model, config, len(saved["history"]))
        optimizer.load_state_dict(saved["optimizer"])
        scheduler.load_state_dict(saved["scheduler"])
        generator.set_state(saved["generator"])
        best, history = saved["best"], saved["history"]
        seconds_before, finished = saved["seconds"], saved["finished"]
        print(f"  continuing after epoch {len(history)}")

    for epoch in range(len(history) + 1, config.max_epochs + 1):
        if finished:
            break
        head_only = epoch <= config.head_epochs
        if epoch == 1 or epoch == config.head_epochs + 1:
            optimizer, scheduler = start_stage(model, config, epoch)
        learning_rate = optimizer.param_groups[0]["lr"]
        train_loss = train_one_epoch(
            model, train_images, train_labels, optimizer, config, generator, head_only
        )

        probabilities = predict(model, val_images, device)
        val_loss = nn.functional.nll_loss(probabilities.clamp_min(1e-8).log(), val_labels).item()
        val_f1 = f1_score(val_labels, probabilities.argmax(dim=1), average="macro")
        if not np.isfinite(train_loss) or not np.isfinite(val_loss):
            raise RuntimeError(f"Training failed at epoch {epoch}: the loss is not a number.")
        scheduler.step(val_f1)

        history.append(
            {
                "epoch": epoch,
                "stage": "head" if head_only else "fine-tune",
                "learning_rate": learning_rate,
                "train_loss": train_loss,
                "val_loss": val_loss,
                "val_macro_f1": float(val_f1),
            }
        )
        pd.DataFrame(history).to_csv(folder / "history.csv", index=False)
        print(
            f"  epoch {epoch:2d}  train loss {train_loss:.4f}  "
            f"val loss {val_loss:.4f}  val macro-F1 {val_f1:.4f}",
            flush=True,
        )

        if val_f1 > best["f1"]:
            best = {"f1": float(val_f1), "epoch": epoch, "state": copy.deepcopy(model.state_dict())}
        elif not head_only and epoch - max(best["epoch"], config.head_epochs) >= config.patience:
            print(f"  stopped early: no improvement for {config.patience} epochs")
            finished = True
        save_progress(
            progress_file,
            asdict(config),
            model=model.state_dict(),
            optimizer=optimizer.state_dict(),
            scheduler=scheduler.state_dict(),
            generator=generator.get_state(),
            best=best,
            history=history,
            seconds=seconds_before + time.perf_counter() - started,
            finished=finished,
        )

    model.load_state_dict(best["state"])
    probabilities = predict(model, val_images, device)
    result = {
        "arch": config.arch,
        "seed": config.seed,
        "best_epoch": best["epoch"],
        "epochs_run": len(history),
        "val_macro_f1": best["f1"],
        "parameters": sum(p.numel() for p in model.parameters()),
        "minutes": round((seconds_before + time.perf_counter() - started) / 60, 1),
        "device": torch.cuda.get_device_name(0) if device.type == "cuda" else "cpu",
        "torch": torch.__version__,
        "config": asdict(config),
        "validation": save_validation_report(folder, probabilities, val_labels, val_ids),
        "history": history,
    }
    save_checkpoint(
        folder / "best.pt",
        model,
        config.arch,
        seed=config.seed,
        epoch=best["epoch"],
        val_macro_f1=float(best["f1"]),
    )
    (folder / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    progress_file.unlink(missing_ok=True)
    print(f"  best macro-F1 {best['f1']:.4f} at epoch {best['epoch']}, {result['minutes']} min")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--arch", choices=ARCHITECTURES, required=True)
    parser.add_argument("--seed", type=int, default=42)
    arguments = parser.parse_args()
    train(Config(arch=arguments.arch, seed=arguments.seed))


if __name__ == "__main__":
    main()
