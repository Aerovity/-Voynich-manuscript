"""Container-side trampoline. Standard library only; must not import ``voynich.paths``
(there is no pyproject.toml inside the container).

``invoke({"fn": "voynich.pkg.mod:func", "arg": <json>})`` imports the target, calls it on
``arg`` and returns an envelope with the JSON result and timings, so the runner can
measure seconds per input and per container.
"""

from __future__ import annotations

import importlib
import json
import os
import time
import traceback
from typing import Any

_BOOT = time.time()  # first import of this module in the container ~ container start


def resolve(fn: str):
    if ":" not in fn or not fn.startswith("voynich."):
        raise ValueError(f"fn must look like 'voynich.pkg.module:function', got {fn!r}")
    mod_name, _, attr = fn.partition(":")
    obj = getattr(importlib.import_module(mod_name), attr)
    if not callable(obj):
        raise TypeError(f"{fn} is not callable")
    return obj


def invoke(payload: dict[str, Any]) -> dict[str, Any]:
    t0 = time.time()
    env: dict[str, Any] = {
        "task_id": os.environ.get("MODAL_TASK_ID", f"local-{os.getpid()}"),
        "boot": _BOOT,
        "t_start": t0,
    }
    try:
        result = resolve(payload["fn"])(payload["arg"])
        env["result"] = json.loads(json.dumps(result))  # enforce JSON-serialisable
        env["ok"] = True
    except Exception as exc:  # reported, not raised, so one bad input does not hide timings
        env["ok"] = False
        env["error"] = f"{type(exc).__name__}: {exc}"
        env["traceback"] = traceback.format_exc()[-4000:]
    env["t_end"] = time.time()
    env["seconds"] = env["t_end"] - t0
    return env
