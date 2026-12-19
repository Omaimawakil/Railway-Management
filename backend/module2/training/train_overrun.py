"""Model 3: probability that a block overruns its planned window."""
import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier as HGC
from sklearn.metrics import (brier_score_loss, classification_report, confusion_matrix, f1_score,
                             recall_score, roc_auc_score)
from sklearn.model_selection import train_test_split

from module2.config import settings as S
from module2.features import builders as B
from module2.training.common import make_pipeline


def train(blocks: list) -> dict:
    blocks = [b for b in blocks if b.get("overrun_flag") is not None and b.get("planned_duration_min")]
    X = B.block_frame(blocks)
    y = np.array([1 if b["overrun_flag"] else 0 for b in blocks])
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=S.TEST_SIZE, random_state=S.RANDOM_STATE, stratify=y)

    model = make_pipeline(B.BLOCK_NUM, B.BLOCK_CAT, HGC(random_state=S.RANDOM_STATE)).fit(Xtr, ytr)
    prob = model.predict_proba(Xte)[:, 1]
    pred = (prob >= 0.5).astype(int)

    # calibration: do predicted probabilities match what really happened?
    edges = [0, S.OVERRUN_LOW_MAX, S.OVERRUN_MEDIUM_MAX, 1.0001]
    calib = {}
    for name, lo, hi in zip(("Low", "Medium", "High"), edges[:-1], edges[1:]):
        m = (prob > lo) & (prob <= hi) if lo > 0 else (prob <= hi)
        calib[name] = {"blocks": int(m.sum()),
                       "avg_predicted": round(float(prob[m].mean()), 3) if m.any() else None,
                       "actual_overrun_rate": round(float(yte[m].mean()), 3) if m.any() else None}
    metrics = {
        "rows_train": int(len(Xtr)), "rows_test": int(len(Xte)),
        "overrun_rate_all_blocks": round(float(y.mean()), 3),
        "ROC_AUC": round(float(roc_auc_score(yte, prob)), 3),
        "overrun_class_recall": round(float(recall_score(yte, pred)), 3),
        "F1": round(float(f1_score(yte, pred)), 3),
        "brier_score": round(float(brier_score_loss(yte, prob)), 4),
        "brier_always_predict_base_rate": round(float(brier_score_loss(yte, np.full(len(yte), ytr.mean()))), 4),
        "confusion_matrix_rows_true_cols_pred": confusion_matrix(yte, pred).tolist(),
        "calibration_by_label": calib,
        "note": "Validated on the simulated Jharkhand prototype dataset only.",
    }
    model.fit(X, y)
    joblib.dump({"model": model, "metrics": metrics}, S.MODELS_DIR / "overrun_model.joblib")
    return metrics
