from datetime import datetime, timedelta
from typing import List

import pandas as pd

from module2.config import settings as S
from module2.inference import registry


def _label(ratio: float) -> str:
    if ratio <= S.GOODS_OPPORTUNITY_MAX:
        return "Opportunity window"
    if ratio <= S.GOODS_LOW_MAX:
        return "Low"
    if ratio <= S.GOODS_MEDIUM_MAX:
        return "Medium"
    return "High"


def forecast_goods(section_id: str, start: datetime, hours: int = 24) -> dict:
    """Expected goods trains per hour for one section, starting at `start` (hourly slots).
    load_ratio = this hour's forecast / the section's average hour; label comes from that ratio.
    Also returns the historical average passenger trains for the same hour (information only)."""
    art = registry.load("goods_model")
    secs = art["sections"]
    sec_code = secs.index(section_id) if section_id in secs else -1
    density = art["density"].get(section_id, 60.0)
    start = start.replace(minute=0, second=0, microsecond=0)
    slots = [start + timedelta(hours=i) for i in range(hours)]
    # average level of this section over a full day type, used as the 'normal' hour
    ref = pd.DataFrame({"sec": sec_code, "hour": range(24), "dow": start.weekday(), "month": start.month, "density": density})
    avg = float(art["model"].predict(ref[art["features"]]).mean()) or 1e-9
    X = pd.DataFrame({"sec": sec_code, "hour": [s.hour for s in slots], "dow": [s.weekday() for s in slots],
                      "month": [s.month for s in slots], "density": density})
    pred = art["model"].predict(X[art["features"]])
    pax = art["passenger_rate"].get(section_id, [0.0] * 24)
    out: List[dict] = []
    for s, g in zip(slots, pred):
        ratio = float(g) / avg
        out.append({"hour_start": s, "goods_expected": round(float(g), 4), "load_ratio": round(ratio, 2),
                    "label": _label(ratio), "passenger_expected_hist": round(pax[s.hour], 4)})
    return {"section_id": section_id, "known_section": sec_code >= 0, "hours": out,
            "opportunity_hours": [h["hour_start"] for h in out if h["label"] == "Opportunity window"]}


def opportunity_windows(section_id: str, day: datetime, min_hours: int = 2) -> List[dict]:
    """Runs of consecutive low-goods-traffic hours in one day, best (lowest average load) first."""
    f = forecast_goods(section_id, day.replace(hour=0), 24)["hours"]
    runs, cur = [], []
    for h in f:
        if h["label"] == "Opportunity window":
            cur.append(h)
        else:
            if len(cur) >= min_hours:
                runs.append(cur)
            cur = []
    if len(cur) >= min_hours:
        runs.append(cur)
    res = [{"start": r[0]["hour_start"], "end": r[-1]["hour_start"] + timedelta(hours=1), "hours": len(r),
            "avg_load_ratio": round(sum(h["load_ratio"] for h in r) / len(r), 2)} for r in runs]
    return sorted(res, key=lambda w: (w["avg_load_ratio"], -w["hours"]))
