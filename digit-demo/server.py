"""Draw-a-character classroom demo: k-nearest neighbours on real handwriting.

Digits  = MNIST (60,000 training images, 28x28).
Letters = EMNIST letters (124,800 training images, 28x28, a-z; upper and lower case share a class).

First time only: python prep.py (turns data/*.parquet into data/*.npz).
Run: uv run --with scikit-learn --with numpy --with pillow python server.py   -> http://localhost:8008
"""
from __future__ import annotations

import base64
import io
import json
import os
import string
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from sklearn.decomposition import PCA
from sklearn.neighbors import KNeighborsClassifier

PORT = int(os.environ.get("PORT", "8008"))
HERE = Path(__file__).resolve().parent
K = 5
TEST_N = 2000  # unseen examples used to report accuracy (kept small so retraining is quick)

MODES = {
    # box = size of the longest side inside the 28x28 image; mass = centre by centre of mass (MNIST) or by box (EMNIST)
    "digits": {"labels": [str(d) for d in range(10)], "box": 20, "mass": True, "sizes": [100, 1000, 10000, 60000]},
    "letters": {"labels": list(string.ascii_uppercase), "box": 24, "mass": False, "sizes": [260, 2600, 26000, 124800]},
}
DATA: dict = {}
STATE: dict = {}


def load(mode: str) -> None:
    d = np.load(HERE / "data" / f"{mode}.npz")
    rng = np.random.default_rng(7)
    test = rng.permutation(len(d["y_test"]))[:TEST_N]
    DATA[mode] = {
        "x": d["x_train"].reshape(len(d["x_train"]), -1),
        "y": d["y_train"].astype(int),
        "order": rng.permutation(len(d["y_train"])),  # same subset every time for a given n
        "tx": d["x_test"].reshape(len(d["x_test"]), -1)[test],
        "ty": d["y_test"].astype(int)[test],
    }


def info(mode: str) -> dict:
    s = STATE[mode]
    return {"mode": mode, "n": s["n"], "accuracy": s["acc"], "test_size": TEST_N,
            "sizes": MODES[mode]["sizes"], "labels": MODES[mode]["labels"]}


def train(mode: str, n: int) -> dict:
    d = DATA[mode]
    n = max(100, min(int(n), len(d["y"])))
    idx = d["order"][:n]
    x = d["x"][idx].astype(np.float32) / 255
    pca = PCA(n_components=50, random_state=7).fit(x)  # 784 pixels -> 50 numbers that keep the shape
    model = KNeighborsClassifier(n_neighbors=K).fit(pca.transform(x), d["y"][idx])
    acc = float(model.score(pca.transform(d["tx"].astype(np.float32) / 255), d["ty"]))
    STATE[mode] = {"pca": pca, "model": model, "idx": idx, "n": n, "acc": acc}
    return info(mode)


def to_28x28(png: bytes, mode: str) -> np.ndarray | None:
    """Make a drawing look like the training images: white ink on black, cropped, scaled, centred, slightly blurred."""
    img = Image.open(io.BytesIO(png)).convert("L")
    ink = Image.eval(img, lambda v: 255 - v)
    box = ink.point(lambda v: 255 if v > 60 else 0).getbbox()
    if not box:
        return None
    crop = ink.crop(box)
    w, h = crop.size
    side = MODES[mode]["box"]
    scale = side / max(w, h)
    nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
    small = crop.resize((nw, nh), Image.LANCZOS)
    canvas = Image.new("L", (28, 28), 0)
    canvas.paste(small, ((28 - nw) // 2, (28 - nh) // 2))
    a = np.asarray(canvas.filter(ImageFilter.GaussianBlur(0.6)), dtype=np.float32)
    if MODES[mode]["mass"] and a.sum() > 0:  # MNIST centres each digit by its centre of mass
        ys, xs = np.indices(a.shape)
        dy, dx = 14 - (ys * a).sum() / a.sum(), 14 - (xs * a).sum() / a.sum()
        a = np.roll(np.roll(a, int(round(dy)), 0), int(round(dx)), 1)
    return np.clip(a * (255 / max(a.max(), 1)), 0, 255)


def predict(mode: str, data_url: str) -> dict:
    png = base64.b64decode(data_url.split(",", 1)[-1])
    x = to_28x28(png, mode)
    if x is None:
        return {"empty": True}
    s, d, labels = STATE[mode], DATA[mode], MODES[mode]["labels"]
    dist, nb = s["model"].kneighbors(s["pca"].transform([x.ravel() / 255]), n_neighbors=K)
    nb_labels = d["y"][s["idx"][nb[0]]]
    votes = np.bincount(nb_labels, minlength=len(labels))
    winner = int(np.argmax(votes))  # ties: first label, same as sklearn
    return {
        "pixels": x.round().astype(int).ravel().tolist(),
        "neighbors": [
            {"label": labels[d["y"][s["idx"][i]]], "pixels": d["x"][s["idx"][i]].tolist(), "distance": round(float(t), 1)}
            for i, t in zip(nb[0], dist[0])
        ],
        "votes": votes.tolist(),
        "prediction": labels[winner],
        "winner": winner,
        "confidence": float(votes[winner] / K),
    }


class Handler(BaseHTTPRequestHandler):
    def _send(self, body: bytes, ctype: str, status: int = 200) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, payload: dict, status: int = 200) -> None:
        self._send(json.dumps(payload).encode(), "application/json", status)

    def do_GET(self) -> None:
        if self.path in ("/", "/index.html"):
            self._send((HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
        elif self.path.startswith("/api/model"):
            mode = self.path.split("mode=")[-1] if "mode=" in self.path else "digits"
            self._json(info(mode if mode in MODES else "digits"))
        elif self.path == "/favicon.ico":
            self._send(b"", "image/x-icon", 204)
        else:
            self._json({"error": "not found"}, 404)

    def do_POST(self) -> None:
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            mode = body.get("mode", "digits")
            if mode not in MODES:
                raise ValueError("mode must be digits or letters")
            if self.path == "/api/predict":
                self._json(predict(mode, body["image"]))
            elif self.path == "/api/train":
                self._json(train(mode, body.get("n", MODES[mode]["sizes"][-1])))
            else:
                self._json({"error": "not found"}, 404)
        except Exception as exc:  # noqa: BLE001 - demo server, report the error to the page
            self._json({"error": str(exc)}, 400)

    def log_message(self, *args) -> None:
        pass


if __name__ == "__main__":
    for m in MODES:
        load(m)
        i = train(m, MODES[m]["sizes"][-1])
        print(f"{m}: trained on {i['n']} examples, {i['accuracy']:.1%} right on {i['test_size']} unseen ones.", flush=True)
    print(f"Open http://localhost:{PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
