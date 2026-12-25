"""Check that this machine is ready for NeuroScanDX.

Run from the project root:  python -m scripts.check_env
Exits with 1 if something required is missing. A missing GPU is only a warning.
"""

import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MIN_PYTHON = (3, 12)


def read_pins(path: Path) -> dict[str, str]:
    """Return {package: version} from a requirements file, following `-r` includes."""
    pins: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.split("#")[0].strip()
        if line.startswith("-r "):
            pins |= read_pins(path.parent / line[3:].strip())
        elif "==" in line:
            name, pinned = line.split("==")
            pins[name.strip()] = pinned.strip()
    return pins


def find_package_problems(pins: dict[str, str]) -> list[str]:
    """Compare installed packages with the pins."""
    problems = []
    for name, pinned in pins.items():
        try:
            # Drop the build tag, so 2.16.0+cu132 matches the pin 2.16.0.
            installed = version(name).split("+")[0]
        except PackageNotFoundError:
            problems.append(f"{name} is not installed (need {pinned})")
            continue
        if installed != pinned:
            problems.append(f"{name} is {installed}, but the project uses {pinned}")
    return problems


def describe_gpu() -> str:
    """Run one small calculation on the GPU, or say why training would use the CPU."""
    import torch

    if not torch.cuda.is_available():
        return "WARN  No CUDA GPU found. The app works on CPU, but training will be slow."
    x = torch.rand(256, 256, device="cuda")
    (x @ x).sum().item()
    memory_gb = torch.cuda.get_device_properties(0).total_memory / 1024**3
    return f"OK    GPU: {torch.cuda.get_device_name(0)}, {memory_gb:.1f} GB"


def main() -> int:
    if sys.version_info < MIN_PYTHON:
        print(f"FAIL  Python {sys.version.split()[0]} is too old. Install Python 3.12.")
        return 1
    print(f"OK    Python {sys.version.split()[0]}")

    pins = read_pins(ROOT / "requirements-dev.txt")
    problems = find_package_problems(pins)
    for problem in problems:
        print(f"FAIL  {problem}")
    if problems:
        print("\nFix: pip install -r requirements-dev.txt")
        return 1
    print(f"OK    {len(pins)} packages match the pinned versions")

    print(describe_gpu())
    return 0


if __name__ == "__main__":
    sys.exit(main())
