"""Scores that go beyond accuracy: is the confidence honest, and does the heatmap hit the tumor?"""

import numpy as np
from scipy.optimize import minimize_scalar

BINS = 10


def expected_calibration_error(
    probabilities: np.ndarray, truth: np.ndarray, bins: int = BINS
) -> tuple[float, list[dict]]:
    """Compare confidence with accuracy, for images grouped by confidence.

    0 is perfect: of all answers given with 80% confidence, 80% are right. Also returns the groups,
    which are the points of a reliability diagram.
    """
    confidence = probabilities.max(axis=1)
    correct = probabilities.argmax(axis=1) == truth
    group = np.minimum((confidence * bins).astype(int), bins - 1)
    error, points = 0.0, []
    for index in np.unique(group):
        inside = group == index
        mean_confidence, accuracy = float(confidence[inside].mean()), float(correct[inside].mean())
        error += inside.mean() * abs(mean_confidence - accuracy)
        points.append(
            {"confidence": mean_confidence, "accuracy": accuracy, "images": int(inside.sum())}
        )
    return float(error), points


def brier_score(probabilities: np.ndarray, truth: np.ndarray) -> float:
    """Mean squared distance to the right answer, summed over classes. 0 is best, 2 is worst."""
    wanted = np.eye(probabilities.shape[1])[truth]
    return float(((probabilities - wanted) ** 2).sum(axis=1).mean())


def apply_temperature(probabilities: np.ndarray, temperature: float) -> np.ndarray:
    """Soften (above 1) or sharpen (below 1) the confidence. The predicted class never changes."""
    scores = np.log(np.clip(probabilities, 1e-12, None)) / temperature
    scores = np.exp(scores - scores.max(axis=1, keepdims=True))
    return scores / scores.sum(axis=1, keepdims=True)


def fit_temperature(probabilities: np.ndarray, truth: np.ndarray) -> float:
    """Find the temperature with the lowest log loss (Guo et al., 2017). Fit on validation only."""

    def log_loss(temperature: float) -> float:
        scaled = apply_temperature(probabilities, temperature)
        return -np.log(np.clip(scaled[np.arange(len(truth)), truth], 1e-12, None)).mean()

    return float(minimize_scalar(log_loss, bounds=(0.05, 10), method="bounded").x)


def dice(predicted: np.ndarray, truth: np.ndarray) -> float:
    """Overlap of two True/False masks. Two empty masks agree, so they score 1."""
    total = predicted.sum() + truth.sum()
    return 1.0 if total == 0 else float(2 * (predicted & truth).sum() / total)


def heatmap_on_tumor(heatmap: np.ndarray, tumor: np.ndarray) -> dict:
    """How well a heatmap (0 to 1) agrees with the true tumor area.

    - peak_inside: the hottest pixel lies on the tumor.
    - heat_inside: the share of all heat that lies on the tumor.
    - focus: heat_inside divided by the tumor's share of the image. 1 is what random heat would get.
    """
    total = float(heatmap.sum())
    inside = float(heatmap[tumor].sum()) / total if total > 0 else 0.0
    return {
        "peak_inside": bool(total > 0 and tumor.flat[int(heatmap.argmax())]),
        "heat_inside": inside,
        "focus": inside / float(tumor.mean()),
    }
