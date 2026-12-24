"""Phase 0 checks: Git ignores what must stay private, and the setup helper works."""

import subprocess
from pathlib import Path

import pytest

from scripts.check_env import find_package_problems, read_pins

ROOT = Path(__file__).resolve().parents[1]


def is_ignored(path: str) -> bool:
    result = subprocess.run(
        ["git", "check-ignore", "--quiet", "--no-index", path], cwd=ROOT, check=False
    )
    assert result.returncode in (0, 1), "git check-ignore failed"
    return result.returncode == 0


@pytest.mark.parametrize(
    "path",
    [
        ".env",
        ".env.local",
        "kaggle.json",
        "data/raw/brisc2025/image.jpg",
        "data/processed/image.png",
        "models/classifier/weights/best_model.pt",
        "models/segmenter/weights/best_unet.pt",
    ],
)
def test_private_and_large_files_are_ignored(path):
    assert is_ignored(path)


@pytest.mark.parametrize(
    "path",
    [
        ".env.example",
        "data/splits/classification_train.csv",
        "models/classifier/model.py",
        "frontend/src/App.jsx",
    ],
)
def test_project_files_are_not_ignored(path):
    assert not is_ignored(path)


def test_read_pins_follows_includes_and_skips_comments(tmp_path):
    (tmp_path / "base.txt").write_text("numpy==1.0  # maths\n")
    (tmp_path / "dev.txt").write_text("# tools\n-r base.txt\npytest==2.0\n")

    assert read_pins(tmp_path / "dev.txt") == {"numpy": "1.0", "pytest": "2.0"}


def test_package_problems_are_reported():
    problems = find_package_problems({"no-such-package-xyz": "1.0", "pytest": "0.0.1"})

    assert len(problems) == 2
    assert "not installed" in problems[0]
    assert "project uses 0.0.1" in problems[1]


def test_readme_says_it_is_not_a_diagnostic_tool():
    readme = (ROOT / "README.md").read_text(encoding="utf-8").lower()
    assert "not a diagnostic tool" in readme
