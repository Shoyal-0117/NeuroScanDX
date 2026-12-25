"""Check preprocessing on every BRISC training and validation image (never the test set).

Run from the project root:  python -m scripts.check_preprocessing
"""

from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from PIL import Image
from sklearn.metrics import f1_score
from sklearn.tree import DecisionTreeClassifier

from backend.services.preprocessing import (
    SEGMENTER_SIZE,
    decode_image,
    find_frame,
    prepare_mask,
    restore_map,
)
from scripts.datasets import RAW_DIR, ROOT


def check_image(paths: tuple[str, str]) -> dict:
    image_path, mask_path = paths
    grey = decode_image((RAW_DIR / image_path).read_bytes())
    frame = find_frame(grey)
    result = {
        "height": frame.height,
        "width": frame.width,
        "box_shape": frame.box_width / frame.box_height,
    }
    if mask_path:
        with Image.open(RAW_DIR / mask_path) as image:
            mask = np.asarray(image.convert("L"))
        tumor = mask > 127
        bottom, right = frame.top + frame.box_height, frame.left + frame.box_width
        kept = tumor[frame.top : bottom, frame.left : right].sum()
        small = prepare_mask(mask, SEGMENTER_SIZE, frame)[0].numpy()
        restored = restore_map(small, frame) > 0.5
        result["tumor_lost"] = 1 - kept / tumor.sum()
        result["round_trip_dice"] = 2 * (restored & tumor).sum() / (restored.sum() + tumor.sum())
    return result


def shape_only_score(table: pd.DataFrame, columns: list[str]) -> float:
    """F1 for "no tumor" when a small decision tree sees only these shape numbers."""
    train, val = table[table["split"] == "train"], table[table["split"] == "val"]
    tree = DecisionTreeClassifier(max_depth=6, random_state=0)
    tree.fit(train[columns], train["label"] == "notumor")
    return f1_score(val["label"] == "notumor", tree.predict(val[columns]))


def main() -> None:
    tables = [
        pd.read_csv(ROOT / f"data/splits/brisc_{split}.csv", keep_default_na=False).assign(
            split=split
        )
        for split in ("train", "val")
    ]
    images = pd.concat(tables, ignore_index=True)
    with ProcessPoolExecutor() as pool:
        rows = pool.map(
            check_image, zip(images["image"], images["mask"], strict=True), chunksize=64
        )
        table = images.join(pd.DataFrame(list(rows)))

    always = (table.loc[table["split"] == "val", "label"] == "notumor").mean()
    print(f"Images checked:                    {len(table)}")
    print(f"Images that lost tumor pixels:     {(table['tumor_lost'] > 0).sum()}")
    print(f"Mask Dice after a round trip:      {table['round_trip_dice'].mean():.3f} mean")
    print("How well shape alone finds 'no tumor' on validation (F1):")
    print(f"  original width and height:       {shape_only_score(table, ['height', 'width']):.2f}")
    print(f"  after trimming and padding:      {shape_only_score(table, ['box_shape']):.2f}")
    print(f"  always answering 'no tumor':     {2 * always / (1 + always):.2f}")


if __name__ == "__main__":
    main()
