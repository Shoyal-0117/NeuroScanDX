"""Train both classifiers with the same settings and seeds, then keep the better one.

Run from the project root:  python -m models.classifier.compare

Each model is trained with three seeds, because one lucky run proves little. The architecture with
the higher mean validation macro-F1 wins, and its best run becomes best_model.pt. Finished runs are
skipped, so this command can be repeated after an interruption.
"""

import json
import shutil
from pathlib import Path
from statistics import mean, stdev

import torch

from models.classifier.model import ARCHITECTURES
from models.classifier.train import RUNS_DIR, Config, train
from models.common import ROOT

SEEDS = (42, 43, 44)
BEST_MODEL = ROOT / "models" / "classifier" / "weights" / "best_model.pt"
REPORT = ROOT / "docs" / "results" / "classifier_validation.json"


def get_result(
    config: Config,
    runs_dir: Path,
    training_data: tuple[torch.Tensor, torch.Tensor] | None = None,
) -> dict:
    """Reuse a finished run if it had exactly the same settings, otherwise train."""
    path = runs_dir / f"{config.arch}_seed{config.seed}" / "result.json"
    if path.exists():
        result = json.loads(path.read_text(encoding="utf-8"))
        if result["config"] == vars(config):
            print(f"{config.arch} seed {config.seed}: already finished")
            return result
    return train(config, runs_dir, training_data=training_data)


def choose_best(results: list[dict]) -> dict:
    """Summarise the runs and pick the winning architecture and its best run."""
    models = {}
    for arch in sorted({result["arch"] for result in results}):
        runs = [result for result in results if result["arch"] == arch]
        scores = [run["val_macro_f1"] for run in runs]
        models[arch] = {
            "mean_val_macro_f1": mean(scores),
            "std_val_macro_f1": stdev(scores) if len(scores) > 1 else 0.0,
            "parameters": runs[0]["parameters"],
        }
    winner = max(models, key=lambda arch: models[arch]["mean_val_macro_f1"])
    best_run = max(
        (result for result in results if result["arch"] == winner),
        key=lambda result: result["val_macro_f1"],
    )
    return {
        "note": "Validation scores from our own runs. The test set was not used.",
        "winner": winner,
        "best_seed": best_run["seed"],
        "models": models,
        "runs": results,
    }


def main() -> None:
    results = [
        get_result(Config(arch=arch, seed=seed), RUNS_DIR)
        for arch in ARCHITECTURES
        for seed in SEEDS
    ]
    summary = choose_best(results)
    source = RUNS_DIR / f"{summary['winner']}_seed{summary['best_seed']}" / "best.pt"
    BEST_MODEL.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, BEST_MODEL)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")

    print()
    for arch, scores in summary["models"].items():
        print(
            f"{arch:16s} val macro-F1 {scores['mean_val_macro_f1']:.4f} "
            f"+/- {scores['std_val_macro_f1']:.4f}"
        )
    print(f"Winner: {summary['winner']} (seed {summary['best_seed']}), saved to {BEST_MODEL}")


if __name__ == "__main__":
    main()
