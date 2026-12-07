# Draw-a-digit / draw-a-letter demo

Interactive k-nearest neighbours demo on real handwritten digits (MNIST) and letters (EMNIST).

## Download data and build `data/*.npz`

The compiled `.npz` files (~47 MB) are not committed. Download the parquet files from Hugging Face into `data/`, then run `prep.py`:

```bash
cd digit-demo
mkdir -p data

# MNIST digits (ylecun/mnist)
curl -L "https://huggingface.co/datasets/ylecun/mnist/resolve/main/mnist/train-00000-of-00001.parquet" -o data/digits-train.parquet
curl -L "https://huggingface.co/datasets/ylecun/mnist/resolve/main/mnist/test-00000-of-00001.parquet" -o data/digits-test.parquet

# EMNIST letters (tanganke/emnist_letters)
curl -L "https://huggingface.co/api/datasets/tanganke/emnist_letters/parquet/emnist-letters/train/0.parquet" -o data/letters-train.parquet
curl -L "https://huggingface.co/api/datasets/tanganke/emnist_letters/parquet/emnist-letters/test/0.parquet" -o data/letters-test.parquet

# Build data/digits.npz and data/letters.npz
uv run --with numpy --with pandas --with pyarrow --with pillow python prep.py
```

## Run

```bash
uv run --with scikit-learn --with numpy --with pillow python server.py
```

Open http://localhost:8008 (starts in about 10 s).

1. Your drawing: "The computer gets only pixels, not the idea of a number."
2. 28×28: "It shrinks your drawing to 784 numbers. That is all it sees."
3. Closest examples: "It finds the 5 real handwritten examples nearest to yours (k-nearest neighbours, k = 5)."
4. Vote + Train: "The 5 neighbours vote. Retrain with 100 examples (65%), then 60,000 (97.6%): more data = better. No rules, it just compares pixels."

Switch to Letters A–Z (EMNIST, 124,800 examples, 89%).

## Test and host

- Headless browser check (while `server.py` runs): `uv run --with playwright python test_demo.py`
- Host on Modal (after building `data/*.npz`): `modal deploy host_modal.py`
