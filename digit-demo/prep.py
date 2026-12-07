"""Decode the downloaded parquet files once into data/*.npz (uint8 28x28, upright)."""
import io
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

D = Path(__file__).resolve().parent / "data"
for name, transpose in (("digits", False), ("letters", True)):  # EMNIST images are stored transposed
    out = {}
    for split in ("train", "test"):
        df = pd.read_parquet(D / f"{name}-{split}.parquet")
        x = np.stack([np.array(Image.open(io.BytesIO(b["bytes"]))) for b in df["image"]])
        if transpose:
            x = x.transpose(0, 2, 1)
        out[f"x_{split}"], out[f"y_{split}"] = x.astype(np.uint8), df["label"].to_numpy().astype(np.int16)
    np.savez_compressed(D / f"{name}.npz", **out)
    print(name, {k: v.shape for k, v in out.items()})
