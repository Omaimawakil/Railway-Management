from typing import Optional

from module2.config import settings as S
from module2.features import builders as B
from module2.inference import registry


def predict_duration(task: dict, resources: Optional[dict] = None) -> dict:
    """Expected repair minutes with an 80% range.
    resources (optional what-if): {"crew_available": int, "material_available": bool, "machine_available": bool}
    Returns {minutes, lower, upper, confidence_pct}. confidence_pct is a prototype indicator: 100 minus the
    relative width of the range, so a wide range (uncertain job) gives a low value and a bigger buffer."""
    art = registry.load("duration_model")
    X = B.task_frame([B.apply_resources(task, resources)], B.DURATION_NUM, B.DURATION_CAT)
    p = float(art["point"].predict(X)[0])
    lo = float(art["lower"].predict(X)[0]) - art["pad"]
    hi = float(art["upper"].predict(X)[0]) + art["pad"]
    p = max(float(S.MIN_REPAIR_MIN), p)
    lo, hi = max(float(S.MIN_REPAIR_MIN), min(lo, p)), max(hi, p)
    conf = max(0.0, min(100.0, 100.0 * (1.0 - (hi - lo) / (2.0 * p))))
    return {"minutes": round(p), "lower": round(lo), "upper": round(hi), "confidence_pct": round(conf, 1)}
