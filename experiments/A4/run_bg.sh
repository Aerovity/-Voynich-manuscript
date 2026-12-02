#!/bin/sh
# background driver: controls then diag batch (each run_map has its own timeouts)
cd "/c/Users/House Computer/Desktop/Voynich manuscript"
export PYTHONIOENCODING=utf-8 PYTHONUTF8=1
timeout 3000 uv run python experiments/A4/run_modal.py run --batch controls --spi 30 --tag b01 --deadline 900 > experiments/A4/run_controls_b01.log 2>&1
timeout 1500 uv run python experiments/A4/run_modal.py run --batch diag --spi 30 --tag d01 --deadline 900 > experiments/A4/run_diag_d01.log 2>&1
echo done > experiments/A4/run_bg.done
