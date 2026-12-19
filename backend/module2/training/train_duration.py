"""Model 2: repair duration with an 80% range (quantile models) and a baseline comparison."""
import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor as HGR
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.model_selection import train_test_split

from module2.config import settings as S
from module2.features import builders as B
from module2.training.common import make_pipeline


def _fit(Xtr, ytr, **kw):
    return make_pipeline(B.DURATION_NUM, B.DURATION_CAT, HGR(random_state=S.RANDOM_STATE, **kw)).fit(Xtr, ytr)


def train(tasks: list) -> dict:
    tasks = [t for t in tasks if (t.get("labels") or {}).get("actual_repair_min") is not None]
    X = B.task_frame(tasks, B.DURATION_NUM, B.DURATION_CAT)
    y = np.array([t["labels"]["actual_repair_min"] for t in tasks], dtype=float)
    idx = np.arange(len(tasks))
    tr, te = train_test_split(idx, test_size=S.TEST_SIZE, random_state=S.RANDOM_STATE)
    lo_q, hi_q = S.DURATION_QUANTILES

    # keep a calibration slice (from the training rows only) to widen the range so that it really
    # covers ~80% of cases (conformalized quantile regression). The test rows are never used here.
    fit_idx, cal_idx = train_test_split(tr, test_size=0.25, random_state=S.RANDOM_STATE)
    lower = _fit(X.iloc[fit_idx], y[fit_idx], loss="quantile", quantile=lo_q)
    upper = _fit(X.iloc[fit_idx], y[fit_idx], loss="quantile", quantile=hi_q)
    miss = np.maximum(lower.predict(X.iloc[cal_idx]) - y[cal_idx], y[cal_idx] - upper.predict(X.iloc[cal_idx]))
    level = min(1.0, (hi_q - lo_q) * (1 + 1 / len(cal_idx)))
    pad = max(0.0, float(np.quantile(miss, level)))
    point = _fit(X.iloc[tr], y[tr])
    p = point.predict(X.iloc[te])
    lo = np.minimum(lower.predict(X.iloc[te]) - pad, p)
    hi = np.maximum(upper.predict(X.iloc[te]) + pad, p)
    yt = y[te]

    # baseline = what the current rule planner does: average of same department/defect/severity
    from collections import defaultdict
    groups = defaultdict(list)
    for i in tr:
        t = tasks[i]
        groups[(t["department"], (t.get("asset") or {}).get("defect_type"), t["labels"].get("severity"))].append(y[i])
    mean_all = float(np.mean(y[tr]))
    base = np.array([np.mean(groups[k]) if len(groups.get(k, [])) >= 5 else mean_all
                     for k in ((tasks[i]["department"], (tasks[i].get("asset") or {}).get("defect_type"),
                                tasks[i]["labels"].get("severity")) for i in te)])

    resid = yt - p
    metrics = {
        "rows_train": int(len(tr)), "rows_test": int(len(te)),
        "MAE_min": round(float(mean_absolute_error(yt, p)), 2),
        "RMSE_min": round(float(mean_squared_error(yt, p) ** 0.5), 2),
        "baseline_rule_planner_MAE_min": round(float(mean_absolute_error(yt, base)), 2),
        "baseline_overall_mean_MAE_min": round(float(mean_absolute_error(yt, np.full_like(yt, mean_all))), 2),
        "residual_percentiles_min": {str(q): round(float(np.percentile(resid, q)), 1) for q in (5, 25, 50, 75, 95)},
        f"range_{int(lo_q*100)}_{int(hi_q*100)}_coverage": round(float(((yt >= lo) & (yt <= hi)).mean()), 3),
        "range_padding_min": round(pad, 2),
        "mean_range_width_min": round(float((hi - lo).mean()), 1),
        "note": "Validated on the simulated Jharkhand prototype dataset only.",
    }
    # refit on all rows for the saved models
    for m in (point, lower, upper):
        m.fit(X, y)
    joblib.dump({"point": point, "lower": lower, "upper": upper, "pad": pad, "metrics": metrics},
                S.MODELS_DIR / "duration_model.joblib")
    return metrics
