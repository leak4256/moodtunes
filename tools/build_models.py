"""Convert the open-source models to one small NumPy file.

You only need this to rebuild src/moodtunes/data/models.npz:
    pip install h5py numpy
    python tools/build_models.py emotion_model.hdf5 haarcascade_frontalface_default.xml haarcascade_eye.xml

emotion_model.hdf5 ships in the `fer` package; the cascades ship in `opencv-python` 4.x.
"""

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import h5py
import numpy as np


def network(path: str) -> dict[str, np.ndarray]:
    arrays = {}
    with h5py.File(path) as f:

        def visit(name: str, item: h5py.HLObject) -> None:
            if isinstance(item, h5py.Dataset):
                parts = name.split("/")
                layer = parts[0]
                arrays[f"net/{layer}/{parts[-1].split(':')[0]}"] = np.asarray(item, np.float32)

        f["model_weights"].visititems(visit)
    return arrays


def cascade(path: str, name: str) -> dict[str, np.ndarray]:
    root = ET.parse(path).getroot()[0]
    features = []
    for item in root.find("features"):
        rects = [[float(v) for v in r.text.split()] for r in item.find("rects")]
        features.append(rects + [[0, 0, 0, 0, 0]] * (3 - len(rects)))
    features = np.array(features, np.float32)
    stumps, sizes, limits = [], [], []
    for stage in root.find("stages"):
        weak = stage.find("weakClassifiers")
        sizes.append(len(weak))
        limits.append(float(stage.find("stageThreshold").text))
        for w in weak:
            node = w.find("internalNodes").text.split()
            assert len(node) == 4, "only single-split cascades are supported"
            left, right = map(float, w.find("leafValues").text.split())
            stumps.append((int(node[2]), float(node[3]), left, right))
    stumps = np.array(stumps, np.float64)
    order = stumps[:, 0].astype(int)
    return {
        f"{name}/size": np.array(int(root.find("width").text)),
        f"{name}/rects": features[order],
        f"{name}/stumps": stumps[:, 1:].astype(np.float32),
        f"{name}/stages": np.array(sizes),
        f"{name}/limits": np.array(limits, np.float32),
    }


if __name__ == "__main__":
    hdf5, face, eye = sys.argv[1:]
    out = Path(__file__).resolve().parent.parent / "src/moodtunes/data/models.npz"
    np.savez_compressed(out, **network(hdf5), **cascade(face, "face"), **cascade(eye, "eye"))
    print(out, out.stat().st_size, "bytes")
