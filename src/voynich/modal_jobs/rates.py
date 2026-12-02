"""Modal prices and hard money limits (USD). Single source of truth for the cost guard.

Rates are USD per second. CPU is per physical core, memory per GiB.
Any GPU not listed in ``GPU_RATES`` is refused (this includes H100, A100-80GB,
H200, B200 and anything larger or unknown).
"""

from __future__ import annotations

GPU_RATES: dict[str, float] = {
    "T4": 0.000150,
    "L4": 0.000206,
    "A10": 0.000275,
    "L40S": 0.000553,
    "A100-40GB": 0.000608,
}

# Names that are refused with a dedicated message (anything unknown is refused too).
FORBIDDEN_GPUS: frozenset[str] = frozenset(
    {"H100", "H100!", "H200", "B200", "B300", "A100-80GB", "A100", "GH200", "MI300X"}
)

CPU_RATE_PER_CORE: float = 0.0000131
MEM_RATE_PER_GIB: float = 0.00000222

SAFETY_FACTOR: float = 1.3

HARD_CAP_USD: float = 100.0  # cumulative + estimate must stay <= this
FREEZE_AT_USD: float = 90.0  # no new job once cumulative >= this
TIER_PI_USD: float = 3.0  # estimate >= this requires approved_by="PI"
TIER_JUSTIFY_USD: float = 15.0  # estimate > this also requires a justification

# Overheads used by the runner's estimates (seconds per container).
COLD_START_S: float = 30.0
DEFAULT_SCALEDOWN_S: int = 5
MAX_SCALEDOWN_S: int = 60
SMOKE_LIMIT_S: float = 120.0
