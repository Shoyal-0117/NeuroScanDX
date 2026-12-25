"""Train the U-Net and keep the epoch with the best validation Dice.

Run from the project root:
    python -m models.segmenter.train                  # seeds 42, 43 and 44
    python -m models.segmenter.train --seeds 42       # one run

Results go to runs/segmenter/seed<seed>/. Finished runs are skipped, and a
stopped run continues after its last finished epoch. The test set is never loaded.
"""

import argparse
import copy
import json
import shutil
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import mean, stdev

import numpy as np
import pandas as pd
import torch

from backend.services.preprocessing import normalise
from models.common import RAW_DIR, ROOT, SPLIT_DIR, load_progress, save_progress, set_seed
from models.segmenter.data import augment, load_split
from models.segmenter.metrics import dice_and_iou, dice_bce_loss
from models.segmenter.unet import THRESHOLD, WIDTHS, UNet, save_checkpoint

RUNS_DIR = ROOT / "runs" / "segmenter"
BEST_MODEL = ROOT / "models" / "segmenter" / "weights" / "best_unet.pt"
REPORT = ROOT / "docs" / "results" / "segmenter_validation.json"
SEEDS = (42, 43, 44)


@dataclass
class Config:
    """Every setting that affects the result. Saved with each run."""

    seed: int = 42
    batch_size: int = 16
    max_epochs: int = 80
    patience: int = 12
    learning_rate: float = 1e-3
    weight_decay: float = 1e-5
    widths: tuple[int, ...] = WIDTHS


def use_mixed_precision(device: torch.device) -> torch.autocast:
    """16-bit maths on the GPU: faster and lighter. Has no effect on the CPU."""
    return torch.autocast(device.type, dtype=torch.bfloat16, enabled=device.type == "cuda")


@torch.inference_mode()
def predict(model: UNet, images: torch.Tensor, device: torch.device) -> torch.Tensor:
    """Return 0/1 masks on the CPU, shape (N, 1, 256, 256)."""
    model.eval()
    masks = []
    for batch in images.split(32):
        with use_mixed_precision(device):
            logits = model(normalise(batch.to(device)))
        masks.append((logits.float().sigmoid() > THRESHOLD).to(torch.uint8).cpu())
    return torch.cat(masks)


def score(predicted: torch.Tensor, masks: torch.Tensor, table: pd.DataFrame) -> tuple[dict, dict]:
    """Return summary scores and the per-image values behind them."""
    dice, iou = (values.numpy() for values in dice_and_iou(predicted, masks))
    has_tumor = masks.bool().flatten(1).any(dim=1).numpy()
    found = predicted.bool().flatten(1).any(dim=1).numpy()
    labels = table["label"].to_numpy()
    summary = {
        "dice_all_images": float(dice.mean()),
        "dice_tumor_images": float(dice[has_tumor].mean()),
        "iou_tumor_images": float(iou[has_tumor].mean()),
        "tumors_missed_completely": int((dice[has_tumor] == 0).sum()),
        "tumor_images": int(has_tumor.sum()),
        "false_tumor_on_healthy": int(found[~has_tumor].sum()),
        "healthy_images": int((~has_tumor).sum()),
        "per_class": {
            label: {
                "dice": float(dice[labels == label].mean()),
                "iou": float(iou[labels == label].mean()),
            }
            for label in sorted(set(labels[has_tumor]))
        },
    }
    details = {
        "dice": dice,
        "iou": iou,
        "tumor_share": masks.float().mean(dim=(1, 2, 3)).numpy(),
    }
    return summary, details


def train_one_epoch(
    model: UNet,
    images: torch.Tensor,
    masks: torch.Tensor,
    optimizer: torch.optim.Optimizer,
    config: Config,
    generator: torch.Generator,
) -> float:
    device = next(model.parameters()).device
    model.train()
    total = 0.0
    for index in torch.randperm(len(images), generator=generator).split(config.batch_size):
        batch, target = augment(images[index].to(device), masks[index].to(device), generator)
        with use_mixed_precision(device):
            logits = model(normalise(batch))
        loss = dice_bce_loss(logits, target)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()
        total += loss.item() * len(index)
    return total / len(images)


def train(
    config: Config,
    runs_dir: Path = RUNS_DIR,
    split_dir: Path = SPLIT_DIR,
    raw_dir: Path = RAW_DIR,
) -> dict:
    started = time.perf_counter()
    set_seed(config.seed)
    generator = torch.Generator().manual_seed(config.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    folder = runs_dir / f"seed{config.seed}"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "result.json").unlink(missing_ok=True)

    train_images, train_masks, _ = load_split("train", split_dir, raw_dir)
    val_images, val_masks, val_table = load_split("val", split_dir, raw_dir)
    print(f"U-Net seed {config.seed} on {device}: {len(train_images)} training images")

    model = UNet(config.widths).to(device)
    optimizer = torch.optim.Adam(
        model.parameters(), lr=config.learning_rate, weight_decay=config.weight_decay
    )
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode="max", factor=0.3, patience=4
    )
    best = {"dice": -1.0, "epoch": 0, "state": None}
    history = []
    seconds_before, finished = 0.0, False

    progress_file = folder / "progress.pt"
    saved = load_progress(progress_file, asdict(config))
    if saved:
        model.load_state_dict(saved["model"])
        optimizer.load_state_dict(saved["optimizer"])
        scheduler.load_state_dict(saved["scheduler"])
        generator.set_state(saved["generator"])
        best, history = saved["best"], saved["history"]
        seconds_before, finished = saved["seconds"], saved["finished"]
        print(f"  continuing after epoch {len(history)}")

    for epoch in range(len(history) + 1, config.max_epochs + 1):
        if finished:
            break
        learning_rate = optimizer.param_groups[0]["lr"]
        loss = train_one_epoch(model, train_images, train_masks, optimizer, config, generator)
        if not np.isfinite(loss):
            raise RuntimeError(f"Training failed at epoch {epoch}: the loss is not a number.")
        summary, _ = score(predict(model, val_images, device), val_masks, val_table)
        dice = summary["dice_all_images"]
        scheduler.step(dice)
        history.append(
            {
                "epoch": epoch,
                "learning_rate": learning_rate,
                "train_loss": loss,
                "val_dice_all_images": dice,
                "val_dice_tumor_images": summary["dice_tumor_images"],
                "false_tumor_on_healthy": summary["false_tumor_on_healthy"],
            }
        )
        pd.DataFrame(history).to_csv(folder / "history.csv", index=False)
        print(
            f"  epoch {epoch:2d}  loss {loss:.4f}  val Dice {dice:.4f}  "
            f"(tumor images {summary['dice_tumor_images']:.4f}, false tumors "
            f"{summary['false_tumor_on_healthy']})",
            flush=True,
        )
        if dice > best["dice"]:
            best = {"dice": dice, "epoch": epoch, "state": copy.deepcopy(model.state_dict())}
        elif epoch - best["epoch"] >= config.patience:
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
    summary, details = score(predict(model, val_images, device), val_masks, val_table)
    val_table[["image_id", "label", "plane"]].assign(**details).sort_values("dice").to_csv(
        folder / "val_scores.csv", index=False
    )
    save_checkpoint(
        folder / "best.pt",
        model,
        config.widths,
        seed=config.seed,
        epoch=best["epoch"],
        val_dice=float(best["dice"]),
    )
    result = {
        "seed": config.seed,
        "best_epoch": best["epoch"],
        "epochs_run": len(history),
        "parameters": sum(p.numel() for p in model.parameters()),
        "minutes": round((seconds_before + time.perf_counter() - started) / 60, 1),
        "device": torch.cuda.get_device_name(0) if device.type == "cuda" else "cpu",
        "torch": torch.__version__,
        "config": {**asdict(config), "widths": list(config.widths)},
        "validation": summary,
        "history": history,
    }
    (folder / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    progress_file.unlink(missing_ok=True)
    print(f"  best val Dice {best['dice']:.4f} at epoch {best['epoch']}, {result['minutes']} min")
    return result


def get_result(config: Config, runs_dir: Path = RUNS_DIR) -> dict:
    """Reuse a finished run if it had exactly the same settings, otherwise train."""
    path = runs_dir / f"seed{config.seed}" / "result.json"
    if path.exists():
        result = json.loads(path.read_text(encoding="utf-8"))
        if result["config"] == {**asdict(config), "widths": list(config.widths)}:
            print(f"U-Net seed {config.seed}: already finished")
            return result
    return train(config, runs_dir)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seeds", type=int, nargs="+", default=SEEDS)
    results = [get_result(Config(seed=seed)) for seed in parser.parse_args().seeds]

    scores = [result["validation"]["dice_all_images"] for result in results]
    best = results[scores.index(max(scores))]
    summary = {
        "note": "Validation scores from our own runs. The test set was not used.",
        "best_seed": best["seed"],
        "mean_dice_all_images": mean(scores),
        "std_dice_all_images": stdev(scores) if len(scores) > 1 else 0.0,
        "runs": results,
    }
    BEST_MODEL.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(RUNS_DIR / f"seed{best['seed']}" / "best.pt", BEST_MODEL)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"\nMean val Dice {summary['mean_dice_all_images']:.4f}. Best seed: {best['seed']}")


if __name__ == "__main__":
    main()
