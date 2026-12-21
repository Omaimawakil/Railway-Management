# ThinkSync - Module 3: Backend + MongoDB

FastAPI + MongoDB backend for the ThinkSync railway maintenance-planning prototype (Jharkhand, simulated data).
It stores the data, serves it to the React frontend, plans maintenance blocks (Plan A / B / C), and keeps alerts and saved plans.

```
React  ->  FastAPI  ->  MongoDB
              |
              +->  planner (app/services/rule_planner.py)   <- stand-in for Module 2 (ML + CP-SAT)
```

* The frontend never reads MongoDB directly; it only calls the API.
* MongoDB is the single runtime data source. The `data/unified/*.jsonl` files are only the seed copy.
* The planner is **rule-based decision support, not machine learning**. See "How planning works" and "Limits".

## 1. Setup

You need Python 3.11+ and a running MongoDB (local or Atlas).

```powershell
cd ThinkSync
python -m venv venv
venv\Scripts\activate            # PowerShell: if blocked, run once:  Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
pip install -r requirements.txt
copy .env.example .env           # then edit .env
```

### Environment variables (`.env`, never commit it)

| Variable | Meaning |
|---|---|
| `MONGO_URI` | MongoDB connection string (kept on the server only) |
| `DB_NAME` | Database name, e.g. `thinksync` (names are case-sensitive) |
| `JWT_SECRET_KEY` | Long random string used to sign login tokens |
| `JWT_ALGORITHM` | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Login lifetime, e.g. `60` |
| `CORS_ORIGINS` | Comma-separated frontend URLs allowed to call the API |
| `GUEST_ACCESS_ENABLED` | Set to `true` to allow read-only demo logins via `POST /api/auth/guest` (default `false`) |

The app refuses to start, with a clear message, if `MONGO_URI`, `DB_NAME` or `JWT_SECRET_KEY` is missing.

### Load the data (one time)

The seed files are in `data/unified/`. Import each into the same database named in `.env`
(use the same `mongoimport` approach you used originally):

```powershell
mongoimport --uri "<MONGO_URI>" --db <DB_NAME> --collection sections            --file data/unified/sections.jsonl
mongoimport --uri "<MONGO_URI>" --db <DB_NAME> --collection maintenance_tasks   --file data/unified/maintenance_tasks.jsonl
mongoimport --uri "<MONGO_URI>" --db <DB_NAME> --collection train_movements     --file data/unified/train_movements.jsonl
mongoimport --uri "<MONGO_URI>" --db <DB_NAME> --collection block_history       --file data/unified/block_history.jsonl
mongoimport --uri "<MONGO_URI>" --db <DB_NAME> --collection resources           --file data/unified/resources.jsonl
mongoimport --uri "<MONGO_URI>" --db <DB_NAME> --collection compatibility_rules --file data/unified/compatibility_rules.jsonl
mongoimport --uri "<MONGO_URI>" --db <DB_NAME> --collection stations            --file data/unified/stations.jsonl
```

Then, from the project folder with the venv active:

```powershell
python scripts/add_task_status.py     # gives every task a task_status (default "Pending"); safe to repeat
python scripts/setup_indexes.py       # indexes + unique IDs
python scripts/seed_admin.py          # asks for the first admin's username and password
python scripts/verify_import.py       # checks counts, duplicate IDs, orphan sections, date types, labels
```

### Run

```powershell
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs` (Swagger). Click **Authorize** and log in; the page forgets the login whenever it is reloaded.

## 2. Roles

| Role | Can do |
|---|---|
| `Admin` | Everything, including creating users and updating any task |
| `Planner` | Read everything, generate plans (`/optimize`), replan, refresh and acknowledge alerts |
| `Engineering/S&T/TRD` (department user) | Read data; update status of tasks **in their own department**; acknowledge their department's alerts; sees only their department's urgent tasks and alerts |
| `Viewer` | Read-only |

A department user needs a `department` (`Engineering`, `S&T` or `TRD`) on their account. Tokens issued before that was set must log in again.

## 3. API overview

All routes are under `/api` and need a login token except `POST /auth/login` and `GET /health`.

| Method | Path | Purpose | Who |
|---|---|---|---|
| POST | `/auth/login` | Get a token | anyone |
| POST | `/auth/guest` | Get a read-only Viewer demo token (when `GUEST_ACCESS_ENABLED=true`) | anyone |
| POST | `/auth/register` | Create a user | Admin |
| GET | `/auth/me` | Current user, role, department | logged in |
| GET | `/health` | Server check | anyone |
| GET | `/sections` | Sections and divisions | logged in |
| GET | `/tasks` | Maintenance tasks (filters, `skip`/`limit`) | logged in |
| GET | `/tasks/urgent` | Open Critical/High tasks, most urgent first, with readiness and shortages | logged in |
| GET | `/tasks/{task_id}` | One task | logged in |
| PATCH | `/tasks/{task_id}/status` | `Pending` / `In Progress` / `Completed` / `Cancelled` | Admin, department user (own tasks) |
| GET | `/traffic`, `/blocks`, `/resources` | Train movements, block history, resources (`skip`/`limit`) | logged in |
| GET | `/dashboard` | KPI summary | logged in |
| GET | `/health-map` | Risk level of every section (`division`, `department`, `status` filters) | logged in |
| GET | `/alerts` | Alert queue (default: Open + Acknowledged) | logged in |
| POST | `/alerts/refresh` | Create any missing alerts from current data (safe to repeat) | Planner, Admin |
| POST | `/alerts/{alert_id}/acknowledge` | Acknowledge an alert | Planner, Admin, department user (own) |
| POST | `/optimize` | Generate Plan A/B/C and save it | Planner, Admin |
| GET | `/plans`, `/plans/{plan_id}` | Saved plans | logged in |
| POST | `/replan` | New plan after a changed condition; old plan becomes `Superseded` | Planner, Admin |
| GET | `/reports/weekly`, `/reports/monthly` | Report data | logged in |

List endpoints take `skip` and `limit` (default 100, maximum 1000; alerts maximum 500; plans maximum 100).

### Errors

Every error has the same shape:

```json
{"error": {"code": "NOT_FOUND", "message": "Task 'X' not found", "path": "/api/tasks/X", "request_id": "ab12cd34"}}
```

| Status | Meaning |
|---|---|
| 400 | Invalid input (bad dates, unknown status, wrong department...) |
| 401 | Not logged in |
| 403 | Your role cannot do this |
| 404 | Task, section, plan or alert not found |
| 409 | Cannot be done in the current state (nothing ready to plan, plan already replanned, alert already resolved) |
| 500 | Unexpected failure (logged with the `request_id`) |

### Planning example

`POST /api/optimize`

```json
{
  "section_id": "JH-RNC-004",
  "planning_horizon": "Weekly",
  "departments": ["Engineering", "S&T", "TRD"],
  "start_date": "2026-09-21",
  "end_date": "2026-09-28",
  "objective": "maximize_maintenance_value"
}
```

Response (shortened; real output on the seed data):

```json
{
  "plan_id": "PLAN-2026-001",
  "section_id": "JH-RNC-004",
  "planning_horizon": "Weekly",
  "status": "Generated",
  "recommended": "A",
  "explanation": "Plan A: Mon 21 Sep 12:30-15:45 - Medium traffic impact, 1 task(s) bundled, 100.0% resource readiness, 90.6% chance of finishing inside the block.",
  "warnings": [],
  "summary": {
    "tasks_considered": 145,
    "tasks_ready": 76,
    "tasks_not_ready_or_excluded": 69,
    "tasks_in_plan_a": 1
  },
  "plans": [
    {
      "label": "A",
      "start": "2026-09-21T12:30:00",
      "end": "2026-09-21T15:45:00",
      "block_minutes": 195,
      "impact": "Medium",
      "impact_index": 63.1,
      "confidence_pct": 90.6,
      "overrun_risk_pct": 53.4,
      "resource_readiness_pct": 100.0,
      "block_type": "Traffic Block",
      "maintenance_value": 18.15,
      "tasks": [
        {
          "sequence": 1,
          "task_id": "TMS-JH-00962",
          "department": "Engineering",
          "defect_type": "Rail Crack",
          "severity": "Critical",
          "est_duration_min": 147
        }
      ]
    },
    {
      "label": "B",
      "start": "2026-09-22T12:30:00",
      "end": "2026-09-22T15:45:00",
      "block_minutes": 195,
      "impact": "Medium",
      "impact_index": 63.1,
      "confidence_pct": 90.6,
      "overrun_risk_pct": 53.4,
      "resource_readiness_pct": 100.0,
      "block_type": "Traffic Block",
      "maintenance_value": 18.15,
      "tasks": [
        {
          "sequence": 1,
          "task_id": "TMS-JH-00962",
          "department": "Engineering",
          "defect_type": "Rail Crack",
          "severity": "Critical",
          "est_duration_min": 147
        }
      ]
    },
    {
      "label": "C",
      "start": "2026-09-23T12:00:00",
      "end": "2026-09-23T14:20:00",
      "block_minutes": 140,
      "impact": "Medium",
      "impact_index": 62.6,
      "confidence_pct": 90.6,
      "overrun_risk_pct": 53.4,
      "resource_readiness_pct": 100.0,
      "block_type": "Signal Disconnection",
      "maintenance_value": 15.18,
      "tasks": [
        {
          "sequence": 1,
          "task_id": "SMMS-JH-00978",
          "department": "S&T",
          "defect_type": "Mechanical Jam",
          "severity": "Critical",
          "est_duration_min": 89
        }
      ]
    }
  ]
}
```

`POST /api/replan` takes `plan_id` and one `trigger`:

| trigger | Extra fields | Effect |
|---|---|---|
| `late_train` | optional `blocked_start`, `blocked_end` | Avoids that window (default: the old Plan A window) |
| `resource_unavailable` | `task_id` or `department` | That task, or that department's tasks, are left out |
| `emergency_task` | `task_id` | The task becomes the first task of Plan A (must be ready) |
| `higher_overrun_risk` | `extra_buffer_min` (1-120) | Longer buffer, longer block |

Constraints from earlier replans are kept when you replan again.

## 4. How planning works

1. Open, maintenance-required tasks of the section and chosen departments are ranked by value = severity weight x overdue factor x risk score.
2. Only tasks whose crew, material and machine are ready are planned. The others are listed under `deferred_tasks` with the reason.
3. Tasks share a block only if `compatibility_rules` allow it. Two tasks of the same department are allowed unless a rule forbids it; two tasks of different departments are **not** bundled unless a rule explicitly allows it.
4. Block length = estimated work (average past repair time for the same department, defect and severity) + 15 min setup/clearance + an overrun buffer sized from past block overruns at similar resource readiness, so the block finishes inside its window about 90% of the time.
5. Every 30-minute start time in the planning period is scored by the expected train traffic at those hours (the section's historical hour-of-day pattern blended with the network average). Plan A is the best window; Plan B is the same work at least 3 hours away; Plan C is a shorter fallback.

The settings (weights, limits, thresholds) are constants at the top of `app/services/rule_planner.py`.
`app/services/optimization_service.py` loads data, calls the planner and saves the result; replacing the one call to
`rule_planner.optimize_blocks` is how the ML models and CP-SAT optimizer from Module 2 plug in later.

## 5. Limits (say these honestly in a demo)

* Everything runs on a simulated dataset. Metrics and plans are not real Indian Railways results.
* The planner is rule-based, not ML and not an exact optimizer.
* Train data is history (2025 to March 2026), not a future timetable. Traffic is "typical trains per hour"; weekdays are not modelled.
* Overrun risk uses resource readiness and the section's history only. Train conflicts, the strongest factor in the block history, cannot be tied to a window without a real timetable.
* Times are plant-local clock times, the same as the train data.

## 6. Scripts

| Script | Purpose |
|---|---|
| `scripts/build_thinksync_db.py` | Builds `data/unified/*.jsonl` from the original CSV archives (uses a path on the author's PC) |
| `scripts/add_task_status.py` | One-time: sets `task_status` on every task |
| `scripts/setup_indexes.py` | Creates indexes and unique IDs in the database named in `.env` |
| `scripts/seed_admin.py` | Creates the first admin (prompts for the password) |
| `scripts/reset_password.py` | Lists users, or resets a password. Local use only |
| `scripts/verify_import.py` | Read-only data checks against the real database |
| `scripts/test_connection.py` | Prints the collections the app can see |

## 7. Tests

The tests use an in-memory mock database loaded from `data/unified/`, so they never touch your real data.

```powershell
pip install -r requirements-dev.txt
pytest -m "not slow"      # about 40 seconds
pytest                    # everything, about 2 minutes (includes the planner end to end)
```

## 8. Security notes

* `.env` and `venv/` are git-ignored; keep it that way. No credentials are in the code.
* Passwords are stored as bcrypt hashes. Tokens are signed with `JWT_SECRET_KEY`.
* CORS only allows the origins in `CORS_ORIGINS`.
* Before any deployment: use a strong `JWT_SECRET_KEY`, delete `scripts/reset_password.py`, and restrict access to MongoDB.
* For a public read-only demo deployment (e.g. Render), set `GUEST_ACCESS_ENABLED=true` and include the deployed frontend URL in `CORS_ORIGINS`. Keep `GUEST_ACCESS_ENABLED=false` locally if you prefer.

## 9. Project layout

```
app/
  main.py                 app, CORS, routers
  database.py             MongoDB connection (reads .env)
  auth/                   password hashing, tokens, role checks
  routes/                 API endpoints
  schemas/                request/response validation (Pydantic)
  services/
    data_service.py       queries
    alert_service.py      persistent alerts
    health_service.py     section health map
    optimization_service.py   loads data, calls the planner, saves plans
    rule_planner.py       the rule-based planner (Module 2 stand-in)
  utils/ exceptions.py logging_config.py
scripts/                  one-time setup and checks
tests/                    pytest suite
data/unified/             seed data (.jsonl)
docs/VERIFICATION_CHECKLIST.md   checklist with evidence columns
```
