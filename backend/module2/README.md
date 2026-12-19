# ThinkSync Module 2 - ML predictions (Stage A + B)

Division of intelligence: ML predicts -> rule engine protects -> CP-SAT schedules -> backend stores -> frontend shows.
This folder currently holds the four ML models. The rule engine and CP-SAT optimizer come next.

## Train (from the project root, venv active)
    pip install -r requirements-module2.txt
    python -m module2.training.train_all
It reads `data/unified/*.jsonl` (or pass `--data-dir`), prints all metrics and writes `module2/models/*.joblib` + `metrics.json`.

## Test
    pytest module2/tests -v -s

## Functions for Module 3 (`from module2.inference import ...`)
| Function | Returns |
|---|---|
| `predict_risk(task)` | risk_score, severity, confidence, ml_severity, escalated_by, probabilities |
| `predict_duration(task, resources=None)` | minutes, lower, upper, confidence_pct |
| `predict_overrun(block_context)` | probability, label (Low/Medium/High) |
| `forecast_goods(section_id, start, hours=24)` | hourly goods forecast, load label, opportunity hours |
| `opportunity_windows(section_id, day, min_hours=2)` | ranked low-traffic windows |

Settings (safety rules, thresholds, split): `module2/config/settings.py`.
All metrics are from the simulated Jharkhand prototype dataset only, never real Indian Railways accuracy.
The safety-rule thresholds in settings.py are prototype values, not official railway limits.
