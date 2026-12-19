# Module 2 Verification Checklist

All ML metrics and comparisons below are **validated on our simulated Jharkhand prototype dataset** (never claimed as real Indian Railways accuracy).

| Stage | Component | Status | Evidence |
|---|---|---|---|
| **A & B** | ML Models (`risk`, `duration`, `overrun`, `goods`) | Complete | `python -m module2.training.train_all` saves `module2/models/*.joblib` & `metrics.json`; `test_ml_models.py` (11 tests) |
| **C** | Rule Engine (`compatibility`, `dependencies`, `blocktype`, `resources`, `corridor`, `engine`) | Complete | `test_rules_*.py` (85 tests across C1–C4 pass/fail matrices and rule-planner parity checks) |
| **D** | CP-SAT Optimiser (`cpsat.py`, `planner.py`) | Complete | OR-Tools CP-SAT bundle & window selection, Plan A/B/C, `PlanOut` output shape; `test_optimizer_cpsat.py` (4 tests) |
| **E** | Confidence-Aware Buffers (`confidence.py`) | Complete | Duration `[lower, upper]` spread + ML overrun risk sizing; `test_confidence_buffers.py` (4 tests) |
| **F** | Replanning & Reason Codes (`replanning/`, `explain/`) | Complete | All 4 triggers (`late_train`, `resource_unavailable`, `emergency_task`, `higher_overrun_risk`) + `REASON_CATALOG`; `test_replanning_and_explain.py` (6 tests) |
| **G** | Backend Integration & Comparison | Complete | `PLANNER_ENGINE=rule\|ml` in `.env` / `.env.example`, `optimization_service._run_planner` with automatic rule fallback, `test_integration_stage_g.py` (4 tests), `python -m module2.scripts.compare_engines` |

## Switching engines
Set `PLANNER_ENGINE=ml` in `backend/.env` to use Module 2 (ML + CP-SAT), or `PLANNER_ENGINE=rule` to use `app/services/rule_planner.py`. If the ML engine raises an unexpected runtime error, `optimization_service._run_planner` automatically falls back to `rule_planner` and appends a warning.
