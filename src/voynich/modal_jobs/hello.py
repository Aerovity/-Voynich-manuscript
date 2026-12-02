"""Modal smoke test: ``uv run modal run src/voynich/modal_jobs/hello.py``.

Smallest possible CPU container; no GPU, no region pin. Returns 2 + 2.
"""

from __future__ import annotations

import modal

app = modal.App("voynich-hello")


@app.function(cpu=0.25, memory=256, timeout=60)
def add() -> int:
    return 2 + 2


@app.local_entrypoint()
def main() -> None:
    print(f"hello result: {add.remote()}")
