"""Download the three datasets from Kaggle into data/raw (about 1.2 GB, no login needed).

Run from the project root:  python -m scripts.download_data
Datasets that are already there are skipped.
"""

import shutil
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from scripts.datasets import RAW_DIR

URL = "https://www.kaggle.com/api/v1/datasets/download/{}"

# Kaggle name -> (folder inside the zip, folder under data/raw)
DATASETS = {
    "briscdataset/brisc2025": ("brisc2025", "brisc2025"),
    "masoudnickparvar/brain-tumor-mri-dataset": (".", "nickparvar"),
    "mateuszbuda/lgg-mri-segmentation": ("kaggle_3m", "lgg"),
}


def download(name: str, inner_folder: str, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    # Work in a temporary folder so a broken download never looks finished.
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        archive = Path(tmp) / "data.zip"
        with urllib.request.urlopen(URL.format(name), timeout=60) as response:
            with archive.open("wb") as file:
                shutil.copyfileobj(response, file)
        extracted = Path(tmp) / "extracted"
        with zipfile.ZipFile(archive) as zipped:
            zipped.extractall(extracted)
        shutil.move(extracted / inner_folder, target)


def main() -> None:
    for name, (inner_folder, folder) in DATASETS.items():
        target = RAW_DIR / folder
        if target.exists():
            print(f"skip      {target} already exists")
            continue
        print(f"download  {name} -> {target}")
        try:
            download(name, inner_folder, target)
        except urllib.error.URLError as error:
            raise SystemExit(
                f"Kaggle refused or dropped the download ({error}). "
                "Wait a few minutes and run this again. Finished datasets are kept."
            ) from error


if __name__ == "__main__":
    main()
