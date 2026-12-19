# ThinkSync Module 3 - Verification Checklist with Evidence

Rule from the project PDF: *a feature is done only when the expected output works, the verification step passes,
and evidence is saved.* Tick `[x]` only after you have saved the evidence (screenshot, response, log or test output).

**How to read the "Automated" column.** `pytest` tests run on an in-memory mock database seeded from `data/unified/`.
They prove the code logic, but not your real MongoDB, so items marked **real DB** still need your own screenshot from `/docs` or Compass.
Run `pytest -m "not slow"` (about 40 s) or `pytest` (about 2 min). Save the terminal output as evidence for every "Automated" item.

Scripts: `python scripts/verify_import.py` (real database, read-only) covers the data-import and integrity items.

Evidence folder suggestion: `docs/evidence/phaseN-item.png`

## Phase 1 - Project setup

| Done | Item | How to verify | Automated | Evidence |
|---|---|---|---|---|
| [ ] | FastAPI project runs, `/docs` opens | `uvicorn app.main:app --reload`, open `/docs` | `test_health_check` | Swagger screenshot |
| [ ] | Virtual environment + requirements file | Install on a clean venv: `pip install -r requirements.txt` | - | install output |
| [ ] | `.env` configuration, secrets outside code | Delete a variable from `.env`; app should stop with a clear message | - | message screenshot, `.env.example` |
| [ ] | CORS for the frontend | Call the API from the frontend's localhost | `test_cors_allows_the_configured_frontend`, `test_cors_rejects_other_origins` | browser request |
| [ ] | Health endpoint | open `/api/health` | `test_health_check` | 200 screenshot |

## Phase 2 - MongoDB

| Done | Item | How to verify | Automated | Evidence |
|---|---|---|---|---|
| [ ] | Database exists | Compass | - (real DB) | Compass screenshot |
| [ ] | All collections exist | Compass: sections, maintenance_tasks, train_movements, block_history, resources, compatibility_rules, stations, users, alerts, optimized_plans, counters | `verify_import.py` (counts) | collection list |
| [ ] | FastAPI reads/writes MongoDB | `PATCH` a task status, `GET` it again | `test_status_update_roundtrip` | before/after |
| [ ] | MongoDB URI only in backend `.env` | Search the repository for the URI/password; check `.env` is in `.gitignore` | - | search result |
| [ ] | Indexes created | `python scripts/setup_indexes.py`, then Compass > Indexes | - (real DB) | index list screenshot |

## Phase 3 - Dataset import

| Done | Item | How to verify | Automated | Evidence |
|---|---|---|---|---|
| [ ] | Every collection matches its seed file | `python scripts/verify_import.py` section 1 | `verify_import.py` | script output |
| [ ] | Sample documents per collection | Compass: open one document of each | - | screenshots |
| [ ] | App reads MongoDB only (no CSV at runtime) | Rename `data/unified` temporarily, restart, use the API | - | API still works |

## Phase 4 - Data integrity

| Done | Item | How to verify | Automated | Evidence |
|---|---|---|---|---|
| [ ] | `section_id` consistent (no orphans) | `verify_import.py` section 3 | `verify_import.py` | output |
| [ ] | Dates are real dates | `verify_import.py` section 4 | `verify_import.py` | output |
| [ ] | Severity / status values consistent | `verify_import.py` section 5 | `verify_import.py` | output |
| [ ] | No duplicate primary IDs | `verify_import.py` section 2 | `verify_import.py` | output |

## Phase 5 - Read APIs

| Done | Item | How to verify | Automated | Evidence |
|---|---|---|---|---|
| [ ] | `GET /api/sections` | `/docs` | `test_sections_route_is_not_doubled` | 200 JSON |
| [ ] | `GET /api/tasks` filters + paging | filter by section/department/severity, `skip`/`limit` | `test_list_endpoints_are_paginated` | filtered JSON |
| [ ] | `GET /api/tasks/{task_id}` 200 and 404 | valid and fake ID | `test_get_task_by_id`, `test_unknown_task_is_404` | both responses |
| [ ] | `GET /api/tasks/urgent` | as Planner and as a department user | `test_urgent_*` (4 tests) | both responses |
| [ ] | `GET /api/traffic`, `/blocks`, `/resources` | `/docs` with filters | `test_list_endpoints_are_paginated` | JSON |
| [ ] | `GET /api/dashboard` | compare counts with the database | `test_dashboard_and_reports_still_work` | KPI response |
| [ ] | `GET /api/health-map` | 52 sections, summary adds up | `test_health_map_*` | JSON |
| [ ] | `GET /api/alerts` sorted by priority | after `POST /api/alerts/refresh` | `test_alert_list_order_filters_and_paging` | JSON |

## Phase 6 - Write / update APIs

| Done | Item | How to verify | Automated | Evidence |
|---|---|---|---|---|
| [ ] | `PATCH` task status | update then fetch | `test_status_update_roundtrip` | before/after |
| [ ] | Acknowledge an alert | `POST /alerts/{id}/acknowledge` | `test_acknowledge_then_resolve_lifecycle` | updated alert |
| [ ] | Completing a task resolves its alert | complete the task, list `status=Resolved` | `test_acknowledge_then_resolve_lifecycle` | resolved alert |
| [ ] | Generated plan is saved | Compass: `optimized_plans` | `test_plan_is_saved_and_reloadable` | document screenshot |
| [ ] | Invalid updates rejected | status `banana` -> 400 | `test_invalid_status_is_rejected` | 400 response |

## Phase 7 - Module 2 data contract

| Done | Item | How to verify | Automated | Evidence |
|---|---|---|---|---|
| [ ] | Input schema defined | `app/schemas/plan.py` (`OptimizeRequest`) and `payload` in `optimization_service._build_plan` | - | file reference |
| [ ] | Maintenance tasks fetched | the plan's `summary.tasks_considered` | `test_only_ready_open_tasks_are_planned_and_others_are_explained` | response |
| [ ] | Traffic data used | plan `impact_index` / `expected_trains` | `test_traffic_profile_prefers_quiet_hours` | response |
| [ ] | Resource readiness used | `deferred_tasks` reasons, `resource_readiness_pct` | `test_only_ready_open_tasks_are_planned_and_others_are_explained` | response |
| [ ] | Compatibility rules used | `reasons`, tests on rules | the 5 rule tests and `test_bundle_never_mixes_incompatible_tasks` in `tests/test_planner_rules.py` | test output |
| [ ] | Missing data handled | optimize on a section/period with nothing to plan -> controlled 409 | `test_a_horizon_too_short_for_any_block_is_a_controlled_409` | 409 response |

## Phase 8 - Optimization API

| Done | Item | How to verify | Automated | Evidence |
|---|---|---|---|---|
| [ ] | `POST /api/optimize` accepts the request | `/docs` | `test_returns_three_distinct_plans` | request + response |
| [ ] | Planner is called | server log line `Plan ... generated` | - | log screenshot |
| [ ] | Plan A / B / C returned | response | `test_returns_three_distinct_plans` | response |
| [ ] | Explanation + confidence returned | `reasons`, `confidence_pct`, `explanation` | `test_each_plan_explains_itself` | response |
| [ ] | Result saved | Compass `optimized_plans` | `test_plan_is_saved_and_reloadable` | document |
| [ ] | `GET /api/plans/{plan_id}` | same ID | `test_plan_is_saved_and_reloadable` | matching JSON |
| [ ] | `POST /api/replan` | each trigger once | `test_replan_chain_keeps_earlier_constraints` | new plan + `changes` |

## Phase 9 - Authentication and security

| Done | Item | How to verify | Automated | Evidence |
|---|---|---|---|---|
| [ ] | Login works (200 and 401) | valid and invalid credentials | `test_login_success_and_failure` | both responses |
| [ ] | Passwords are hashed | Compass: `users` document | `test_passwords_are_stored_hashed` | hashed value |
| [ ] | Protected routes need a token | call without token | `test_protected_routes_need_a_token` | 401 |
| [ ] | Roles enforced (at least two roles) | Viewer cannot optimize/update | `test_optimize_needs_login_and_the_right_role`, `test_status_update_permissions`, `test_refresh_is_restricted` | 403 responses |
| [ ] | Secrets not in Git | search repository for URI / passwords | - | search result |

Audit note (automated search of the project files): no connection string with credentials or password is written in the code;
`.env`, `venv/` and `logs/` are git-ignored. The default admin password that used to be in `scripts/seed_admin.py` has been removed.

## Phase 10 - Errors and logs

| Done | Item | How to verify | Automated | Evidence |
|---|---|---|---|---|
| [ ] | 400/422 for bad input | malformed request | `test_optimize_rejects_bad_input` | error response |
| [ ] | 404 for a missing record | fake ID | `test_unknown_task_is_404`, `test_missing_or_protected_plan_routes` | 404 |
| [ ] | 409 for conflicts | replan an old plan | `test_replan_chain_keeps_earlier_constraints` | 409 |
| [ ] | 500 handling for planner failure | planner failures are caught and returned as controlled errors (409) or logged (500) | - | log + response |
| [ ] | Logs show requests and events | run a normal and a failed request; check `logs/` | - | log screenshot |

## Phase 11 - Frontend integration (when the frontend exists)

| Done | Item | Evidence |
|---|---|---|
| [ ] | Frontend reads sections and tasks | screenshot |
| [ ] | Dashboard KPIs match the API | UI vs Swagger |
| [ ] | Optimize button calls the real API (no hard-coded plan) | network tab + result |
| [ ] | Plan A/B/C displayed correctly | JSON vs UI |
| [ ] | Alerts and replan flow work | screen recording |

## Final demo readiness

| Done | Item | How to verify | Evidence |
|---|---|---|---|
| [ ] | Backend starts with one command | restart on another laptop: `uvicorn app.main:app --reload` | command in README |
| [ ] | MongoDB connection stable | restart backend and reconnect | log |
| [ ] | Import process documented and repeatable | follow README "Load the data" on an empty database | second person verifies |
| [ ] | APIs documented in Swagger | open `/docs` | screenshot |
| [ ] | Optimize works end to end | UI/Swagger -> MongoDB -> plan -> reload | screen recording |
| [ ] | Plan saved and reloadable | reload the plan after a server restart | screenshot |
| [ ] | No CSV dependency at runtime | rename `data/unified`, restart, use the API | verification |
| [ ] | No credentials in Git/frontend | repository audit | audit note |
| [ ] | README complete | a second member follows it from a clean setup | sign-off |

## Sign-off

| Role | Name | Date | Verified |
|---|---|---|---|
| Backend member 1 | | | [ ] |
| Backend member 2 | | | [ ] |
| Module 2 integration member | | | [ ] |
| Frontend integration member | | | [ ] |
| Team lead / final check | | | [ ] |
