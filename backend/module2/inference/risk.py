from module2.config import settings as S
from module2.features import builders as B
from module2.inference import registry

_RANK = {s: i for i, s in enumerate(S.SEVERITY_ORDER)}
_OPS = {">=": lambda a, b: a >= b, ">": lambda a, b: a > b}


def _fired_rules(task: dict) -> list:
    row = B.task_row(task)
    fired = []
    for r in S.SAFETY_RULES:
        v = row.get(r["field"])
        if v != v or not _OPS[r["op"]](v, r["value"]):          # NaN or not met
            continue
        if any(not (row.get(k) == row.get(k) and row.get(k) >= need) for k, need in (r.get("also") or {}).items()):
            continue
        fired.append(r)
    return fired


def predict_risk(task: dict) -> dict:
    """Risk of leaving this maintenance task undone.
    Returns {risk_score 0-100, severity, confidence 0-100, ml_severity, escalated_by[], probabilities{}}.
    A hard safety rule can only raise the severity (and lift the score to that severity's floor)."""
    art = registry.load("risk_model")
    X = B.task_frame([task], B.RISK_NUM, B.RISK_CAT)
    score = float(min(100.0, max(0.0, art["score_model"].predict(X)[0])))
    proba = art["severity_model"].predict_proba(X)[0]
    classes = list(art["severity_model"].classes_)
    ml_sev = classes[int(proba.argmax())]
    severity, escalated = ml_sev, []
    for rule in _fired_rules(task):
        escalated.append(rule["id"])
        if _RANK[rule["min_severity"]] > _RANK[severity]:
            severity = rule["min_severity"]
    if severity != ml_sev:
        score = max(score, S.SEVERITY_SCORE_FLOOR.get(severity, 0.0))
    return {
        "risk_score": round(score, 1),
        "severity": severity,
        "confidence": round(float(proba.max()) * 100, 1),
        "ml_severity": ml_sev,
        "escalated_by": escalated,
        "probabilities": {c: round(float(p), 3) for c, p in zip(classes, proba)},
    }
