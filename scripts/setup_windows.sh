#!/usr/bin/env bash
# Set up NeuroScanDX on Windows. Run from the project folder in Git Bash:
#   bash scripts/setup_windows.sh
# Everything is installed inside .venv, never into Anaconda or another Python.
# Add "cpu" at the end if the computer has no NVIDIA GPU.

set -euo pipefail  # stop at the first error
cd "$(dirname "$0")/.."

BUILD="${1:-cu132}"
PYTHON=".venv/Scripts/python.exe"

if ! py -3.12 --version >/dev/null 2>&1; then
    echo "Python 3.12 is missing. Install it with:  py install 3.12"
    echo "Then run this script again. Nothing was changed."
    exit 1
fi

if [ ! -x "$PYTHON" ]; then
    echo "Creating .venv ..."
    py -3.12 -m venv .venv
fi

echo "Installing packages (PyTorch is large) ..."
"$PYTHON" -m pip install torch==2.16.0 torchvision==0.29.1 \
    --index-url "https://download.pytorch.org/whl/$BUILD"
"$PYTHON" -m pip install -r requirements-dev.txt

"$PYTHON" -m nbstripout --install
"$PYTHON" -m scripts.check_env
"$PYTHON" -m pytest -q

echo
echo "Setup finished. In each new terminal, first run:  source .venv/Scripts/activate"
