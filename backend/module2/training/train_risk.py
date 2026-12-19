"""Model 1: risk / priority. Two parts: a regressor for risk_score (0-100) and a classifier for severity."""
import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.metrics import (classification_report, confusion_matrix, f1_score, mean_absolute_error,
                             r2_score)
from sklearn.model_selection import train_test_split

from module2.config import settings as S
from module2.features import builders as B
from module2.training.common import make_pipeline


def train(tasks: list) -> dict:
    tasks = [t for t in tasks if (t.get("labels") or {}).get("risk_score") is not None
             and (t.get("labels") or {}).get("severity") in S.SEVERITY_ORDER]
    X = B.task_frame(tasks, B.RISK_NUM, B.RISK_CAT)
    score = np.array([t["labels"]["risk_score"] for t in tasks], dtype=float)
    sev = np.array([t["labels"]["severity"] for t in tasks])
    Xtr, Xte, str_, ste, vtr, vte = train_test_split(
        X, score, sev, test_size=S.TEST_SIZE, random_state=S.RANDOM_STATE, stratify=sev)

    reg = make_pipeline(B.RISK_NUM, B.RISK_CAT, HistGradientBoostingRegressor(random_state=S.RANDOM_STATE))
    reg.fit(Xtr, str_)
    clf = make_pipeline(B.RISK_NUM, B.RISK_CAT, HistGradientBoostingClassifier(random_state=S.RANDOM_STATE))
    clf.fit(Xtr, vtr)

    p_score, p_sev = reg.predict(Xte), clf.predict(Xte)
    labels = S.SEVERITY_ORDER
    report = classification_report(vte, p_sev, labels=labels, output_dict=True, zero_division=0)
    metrics = {
        "rows_train": int(len(Xtr)), "rows_test": int(len(Xte)),
        "class_counts_all": {k: int((sev == k).sum()) for k in labels},
        "score_MAE": round(float(mean_absolute_error(ste, p_score)), 2),
        "score_R2": round(float(r2_score(ste, p_score)), 3),
        "severity_accuracy": round(float((p_sev == vte).mean()), 3),
        "severity_macro_F1": round(float(f1_score(vte, p_sev, average="macro", labels=labels)), 3),
        "severity_weighted_F1": round(float(f1_score(vte, p_sev, average="weighted")), 3),
        "per_class": {k: {m: round(report[k][m], 3) for m in ("precision", "recall", "f1-score")} | {"support": int(report[k]["support"])}
                      for k in labels if k in report},
        "confusion_matrix_rows_true_cols_pred": {"labels": labels,
                                                 "matrix": confusion_matrix(vte, p_sev, labels=labels).tolist()},
        "note": "Validated on the simulated Jharkhand prototype dataset only. 'Low' has very few examples.",
    }
    artefact = {"score_model": reg, "severity_model": clf, "labels": labels, "metrics": metrics}
    # refit on all rows for the saved model (metrics above come from the held-out split)
    reg.fit(X, score)
    clf.fit(X, sev)
    artefact["labels"] = list(clf.classes_)
    joblib.dump(artefact, S.MODELS_DIR / "risk_model.joblib")
    return metrics
