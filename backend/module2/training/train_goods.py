"""Model 4: expected goods trains per section and hour (time-aware split: train before 2026, test 2026)."""
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor as HGR
from sklearn.metrics import mean_absolute_error, mean_poisson_deviance

from module2.config import settings as S

FEATURES = ["sec", "hour", "dow", "month", "density"]


def _date(entry):
    v = entry.get("$date") if isinstance(entry, dict) else entry
    return pd.to_datetime(v, errors="coerce", utc=True).tz_localize(None) if v else pd.NaT


def build_grid(sections: list, movements: list):
    secs = sorted(s["section_id"] for s in sections)
    density = {s["section_id"]: float(s.get("traffic_density") or 60) for s in sections}
    goods = pd.DataFrame([{"section_id": m["section_id"], "ts": _date(m.get("scheduled_entry"))}
                          for m in movements if m.get("train_category") == "goods"]).dropna()
    goods["date"], goods["hour"] = goods.ts.dt.normalize(), goods.ts.dt.hour
    days = pd.date_range(goods.date.min(), goods.date.max())
    counts = goods.groupby(["section_id", "date", "hour"]).size()
    grid = counts.reindex(pd.MultiIndex.from_product([secs, days, range(24)],
                                                     names=["section_id", "date", "hour"]), fill_value=0)
    grid = grid.rename("y").reset_index()
    grid["sec"] = grid.section_id.map({s: i for i, s in enumerate(secs)})
    grid["dow"], grid["month"] = grid.date.dt.dayofweek, grid.date.dt.month
    grid["density"] = grid.section_id.map(density)
    pax = pd.DataFrame([{"section_id": m["section_id"], "hour": m.get("hour"), "ts": _date(m.get("scheduled_entry"))}
                        for m in movements if m.get("train_category") == "passenger"]).dropna(subset=["hour"])
    n_days = len(days)
    pax_rate = {s: [0.0] * 24 for s in secs}
    for (sec, hr), n in pax.groupby(["section_id", "hour"]).size().items():
        pax_rate[sec][int(hr)] = n / n_days
    return grid, secs, density, pax_rate


def train(sections: list, movements: list) -> dict:
    grid, secs, density, pax_rate = build_grid(sections, movements)
    cut = pd.Timestamp(S.GOODS_TRAIN_END)
    tr, te = grid[grid.date < cut], grid[grid.date >= cut]
    model = HGR(loss="poisson", max_iter=200, learning_rate=0.05, random_state=S.RANDOM_STATE).fit(tr[FEATURES], tr.y)
    p = model.predict(te[FEATURES])
    hour_avg = te.hour.map(tr.groupby("hour").y.mean())
    te = te.assign(p=p, base=hour_avg.values)
    win = te.assign(w=te.hour // 6).groupby(["section_id", "date", "w"])[["y", "p", "base"]].sum()
    metrics = {
        "train_rows": int(len(tr)), "test_rows": int(len(te)), "test_period": f"{S.GOODS_TRAIN_END} onwards",
        "hourly_MAE_model": round(float(mean_absolute_error(te.y, te.p)), 5),
        "hourly_MAE_hour_average_baseline": round(float(mean_absolute_error(te.y, te.base)), 5),
        "poisson_deviance_model": round(float(mean_poisson_deviance(te.y, np.clip(te.p, 1e-6, None))), 4),
        "poisson_deviance_baseline": round(float(mean_poisson_deviance(te.y, np.clip(te.base, 1e-6, None))), 4),
        "window6h_MAE_model": round(float(mean_absolute_error(win.y, win.p)), 4),
        "window6h_RMSE_model": round(float(np.sqrt(((win.y - win.p) ** 2).mean())), 4),
        "window6h_MAE_hour_average_baseline": round(float(mean_absolute_error(win.y, win.base)), 4),
        "note": ("In this simulated data goods traffic depends almost only on the hour of day (night peak); "
                 "day of week, month and section add no measurable signal, so the model roughly ties the "
                 "hour-average baseline. Validated on the simulated Jharkhand dataset only."),
    }
    model.fit(grid[FEATURES], grid.y)
    joblib.dump({"model": model, "sections": secs, "density": density, "passenger_rate": pax_rate,
                 "features": FEATURES, "metrics": metrics}, S.MODELS_DIR / "goods_model.joblib")
    return metrics
