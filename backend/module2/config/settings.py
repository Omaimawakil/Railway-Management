"""All prototype settings for Module 2 in one place. Edit here, not in the code."""
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = Path(__file__).resolve().parents[1] / "models"
DEFAULT_DATA_DIR = Path(os.getenv("THINKSYNC_DATA_DIR", PROJECT_ROOT / "data" / "unified"))

RANDOM_STATE = 42
TEST_SIZE = 0.20

SEVERITY_ORDER = ["Low", "Medium", "High", "Critical"]

# ------------------------------------------------------------ hard safety rules (risk model)
# PROTOTYPE values chosen by the ThinkSync team, NOT official Indian Railways limits.
# A rule can only RAISE a severity, never lower it. ML never overrides a rule.
SAFETY_RULES = [
    {"id": "SAFE-01", "field": "rail_wear_mm", "op": ">=", "value": 7.0, "min_severity": "High",
     "text": "rail wear at or above 7.0 mm"},
    {"id": "SAFE-02", "field": "previous_failures_12m", "op": ">=", "value": 6, "min_severity": "High",
     "text": "6 or more failures in the last 12 months"},
    {"id": "SAFE-03", "field": "overdue_hours", "op": ">=", "value": 504, "also": {"previous_failures_12m": 4},
     "min_severity": "Critical", "text": "overdue 21+ days with 4+ failures in 12 months"},
]
# when a rule lifts a severity, the risk score is lifted at least to this floor
SEVERITY_SCORE_FLOOR = {"High": 60.0, "Critical": 75.0}

# ------------------------------------------------------------ labels shown to the dashboard
OVERRUN_LOW_MAX = 0.40        # probability <= 0.40 -> Low, <= 0.65 -> Medium, else High
OVERRUN_MEDIUM_MAX = 0.65

DURATION_QUANTILES = (0.10, 0.90)   # range shown for repair time (80% interval)
MIN_REPAIR_MIN = 10

# goods load label = predicted goods trains / that section's average hour
GOODS_OPPORTUNITY_MAX = 0.60   # <= 0.60 of average -> "Opportunity window"
GOODS_LOW_MAX = 0.90
GOODS_MEDIUM_MAX = 1.30        # above this -> "High"

GOODS_TRAIN_END = "2026-01-01"  # time-aware split: train before, test from this date

# ------------------------------------------------------------ optimiser & planner objective constants
SEVERITY_WEIGHT = {"Critical": 10, "High": 6, "Medium": 3, "Low": 1}  # multiplier for task maintenance value by severity
MAX_TASKS_PER_BLOCK = 4       # maximum number of tasks bundled into a single maintenance block
MAX_WORK_MIN = 240            # maximum total repair work minutes allowed in one block
SHORT_TASK_MIN = 90           # max duration (minutes) for a single-task Plan C fallback
SETUP_CLEARANCE_MIN = 15      # fixed setup, testing, and track-clearance time added to every block
PER_TASK_SWITCH_MIN = 5       # transition time added between consecutive tasks in a bundle
MIN_BUFFER_MIN = 10           # minimum overrun buffer (minutes) added to any planned block
MAX_BUFFER_MIN = 60           # maximum base overrun buffer (minutes) before any replanning extra buffer
SLOT_MIN = 30                 # candidate window start step size (minutes)
MIN_SEPARATION_MIN = 180      # minimum gap (minutes) between Plan A, Plan B, and Plan C windows
IMPACT_LOW_MAX = 50           # traffic impact index <= 50 -> Low; <= 65 -> Medium; > 65 -> High
IMPACT_MEDIUM_MAX = 65        # upper bound for Medium traffic impact index
