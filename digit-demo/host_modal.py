"""Host the digit/letter classroom demo on Modal at a public HTTPS URL (no secrets).

Deploy: modal deploy host_modal.py
Stop:   modal app stop digit-demo
Logs:   modal app logs digit-demo
"""
import os
import subprocess
from pathlib import Path

import modal

ROOT = Path(__file__).resolve().parent
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("numpy", "scikit-learn", "pillow")
    .add_local_file(ROOT / "server.py", "/app/server.py")
    .add_local_file(ROOT / "index.html", "/app/index.html")
    .add_local_file(ROOT / "data" / "digits.npz", "/app/data/digits.npz")
    .add_local_file(ROOT / "data" / "letters.npz", "/app/data/letters.npz")
)
app = modal.App("digit-demo", image=image)


@app.function(min_containers=1, max_containers=1, cpu=1.0, memory=2048)
@modal.concurrent(max_inputs=50)
@modal.web_server(port=8008, startup_timeout=120)
def web():
    env = {**os.environ, "PORT": "8008", "PYTHONUNBUFFERED": "1"}
    subprocess.Popen(["python", "/app/server.py"], env=env, cwd="/app")
