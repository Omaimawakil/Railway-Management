from module2.config import settings as S
from module2.features import builders as B
from module2.inference import registry


def overrun_label(p: float) -> str:
    return "Low" if p <= S.OVERRUN_LOW_MAX else "Medium" if p <= S.OVERRUN_MEDIUM_MAX else "High"


def predict_overrun(block_context: dict) -> dict:
    """Probability that the whole block runs past its planned window.
    block_context keys: planned_duration_min, tasks_count, departments (list) or departments_count,
    resource_readiness_pct (0-100), train_conflicts, block_type.
    Returns {probability 0-1, label Low/Medium/High}."""
    art = registry.load("overrun_model")
    p = float(art["model"].predict_proba(B.block_frame([block_context]))[0, 1])
    return {"probability": round(p, 4), "label": overrun_label(p)}
