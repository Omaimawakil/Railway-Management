"""Train and evaluate all four ML models.   Run from the project root:

    python -m module2.training.train_all
    python -m module2.training.train_all --data-dir "C:\\path\\to\\data\\unified"
"""
import argparse
import json
import time

from module2.config import settings as S
from module2.training import train_duration, train_goods, train_overrun, train_risk
from module2.training.common import read_jsonl


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=str(S.DEFAULT_DATA_DIR))
    args = ap.parse_args()
    from pathlib import Path
    d = Path(args.data_dir)
    S.MODELS_DIR.mkdir(parents=True, exist_ok=True)
    tasks = read_jsonl(d / "maintenance_tasks.jsonl")
    blocks = read_jsonl(d / "block_history.jsonl")
    sections = read_jsonl(d / "sections.jsonl")
    movements = read_jsonl(d / "train_movements.jsonl")
    print(f"Loaded {len(tasks)} tasks, {len(blocks)} blocks, {len(sections)} sections, {len(movements)} train movements")

    report = {}
    for name, fn in (("risk", lambda: train_risk.train(tasks)),
                     ("duration", lambda: train_duration.train(tasks)),
                     ("overrun", lambda: train_overrun.train(blocks)),
                     ("goods_forecast", lambda: train_goods.train(sections, movements))):
        t0 = time.time()
        report[name] = fn()
        print(f"\n=== {name} model ({time.time() - t0:.1f}s) ===")
        print(json.dumps(report[name], indent=2))
    (S.MODELS_DIR / "metrics.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nSaved models and metrics.json in {S.MODELS_DIR}")


if __name__ == "__main__":
    main()
