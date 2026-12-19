# ThinkSync: project context (Module 3: backend + frontend)

Last updated: 17 Dec 2026. Paste or upload this file at the start of a new chat so work can continue without re-explaining.

## 1. The user and how to work with her

- **User:** Omaima Wakil, B.Tech CSE, semester 7, Amity University Jharkhand. Beginner with APIs.
- **Setup:** Windows, VS Code with its built-in terminal (PowerShell). Project folder: `C:\Users\Omaima\Desktop\Railway management\ThinkSync`. Python 3.13 in `venv`. MongoDB runs locally at `localhost:27017`, database `thinksync`, viewed in Compass.
- **How she wants to work:**
  - 2 to 3 steps at a time.
  - Never assume anything about her code. She supplies the code.
  - Exact commands and click-by-click instructions, written for VS Code terminals.
- **How files are delivered:** a zip containing only new or changed files, with project-relative paths (for the frontend the top folder is `frontend/`). She extracts it, copies the contents into her project and chooses **Replace**. A zip cannot delete files, so say so when a file is no longer needed.
- **Goal:** a hackathon (SIH-style) prototype that also works as a resume project. She is adding an **AI/ML optimiser later** (see section 6).
- **Common slips to watch for:** forgetting `venv\Scripts\activate` (gives `No module named 'dotenv'`), closing the terminals, and forgetting passwords (use `scripts/reset_password.py`).

## 2. Project

Railway maintenance-block planning for Jharkhand, on simulated data. Three modules:

1. **Module 1:** React frontend (built in this chat by Claude, see section 4).
2. **Module 2:** AI/ML and CP-SAT optimisation (not built yet). A rule-based planner stands in for it, behind one swap point.
3. **Module 3:** FastAPI + MongoDB + APIs + integration. This is the user's part.

## 3. Backend (verified by the user in Swagger, steps 1 to 8 done)

- **Stack:** FastAPI, async Motor, pydantic 2, JWT with bcrypt. Everything is under the `/api` prefix. Swagger is at `http://127.0.0.1:8000/docs`.
- **Run:** `venv\Scripts\activate` then `uvicorn app.main:app --reload`.
- **Collections:** `sections` (52), `maintenance_tasks` (10,000, all three departments in one collection), `train_movements` (30,000), `block_history` (6,000), `resources` (600), `compatibility_rules` (12), `stations` (37, unused by the app), `users`, plus `alerts`, `optimized_plans` and `counters`. Seed data is in `data/unified/*.jsonl`.
- **Errors:** always `{"error": {"code", "message", "path", "request_id", "details?"}}`. Validation errors return **400**, not 422 (`VALIDATION_STATUS`).
- **Login:** `POST /api/auth/login` takes form fields `username` and `password` and returns `access_token`. Tokens last 60 minutes and carry the user's role and department.
- **Roles:** `Admin`, `Planner`, `Viewer`, and `Engineering/S&T/TRD` (a department role, which also needs a `department`: Engineering, S&T or TRD).
- **Env (`.env`):** `MONGO_URI`, `DB_NAME`, `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `CORS_ORIGINS` (default allows `http://localhost:3000` and `http://localhost:5173`).

### Endpoints and who may call them

| Endpoint | Who | Notes |
|---|---|---|
| `POST /auth/login` | anyone | |
| `GET /auth/me` | any signed-in user | returns `user_id`, `username`, `full_name`, `role`, `department` |
| `POST /auth/register` | Admin | creates users |
| `GET /health` | anyone | returns `{"status":"ok"}` |
| `GET /sections` | any | `?division=` |
| `GET /tasks`, `GET /tasks/{id}` | any | `limit` up to 1000 |
| `GET /tasks/urgent` | any | open Critical/High, most urgent first, `limit` max **100** (default 20); department users forced to their own department |
| `PATCH /tasks/{id}/status` | Admin, department users (own department only) | Pending, In Progress, Completed, Cancelled. Completed or Cancelled also resolves the task's alert |
| `GET /alerts` | any | no total in the reply; department users see their own department; default status is Open + Acknowledged |
| `POST /alerts/refresh` | Planner, Admin | creates missing alerts, safe to repeat |
| `POST /alerts/{id}/acknowledge` | Planner, Admin, department users (own department's alerts) | |
| `GET /health-map` | any | `?division&department&status`; department users forced to their department |
| `POST /optimize` | Planner, Admin | saves `PLAN-YYYY-NNN` |
| `POST /replan` | Planner, Admin | triggers: `late_train`, `resource_unavailable`, `emergency_task`, `higher_overrun_risk`; old plan becomes `Superseded`; a Superseded plan cannot be replanned again |
| `GET /plans`, `GET /plans/{id}` | any | `/plans` has no total, `limit` max 100 |
| `/dashboard`, `/reports/weekly`, `/reports/monthly`, `/resources`, `/blocks`, `/traffic` | any | exist in the backend, **not used by the frontend yet** |

### Rules and constants (prototype settings, tunable)

- **Alert rules:** Critical overdue open tasks, and blocks that overran by 45 minutes or more. A task completed or cancelled resolves its alert.
- **Health:** `risk_index = 0.5 * avg open risk + 0.3 * %critical + 0.2 * %overdue`. Critical at 75 or more, At Risk at 65 or more, Watch at 55 or more, otherwise Healthy.
- **Planner (`app/services/rule_planner.py`, pure Python, rule-based, not ML):**
  - Only tasks with crew, material and machine ready are planned. The rest appear in `deferred_tasks` with a reason.
  - Bundling follows `compatibility_rules`, with at most 4 tasks and 240 work minutes per block, and a task is kept only if value per block minute stays at 85% or more.
  - Block length = work time + 15 min setup + an overrun buffer sized for about 10% residual overrun risk.
  - Traffic impact is Low up to 50, Medium up to 65, otherwise High.
  - Plan A is the best window, Plan B is at least 3 hours away, Plan C is a shorter fallback.
  - Weights and thresholds are constants at the top of `rule_planner.py`.
- **Known planner limits:** train data is history (2025 to March 2026), not a future timetable. Weekdays are not modelled. Overrun risk ignores train conflicts. Times are plant-local clock time.

### Quality tooling

- `pytest`: 65 tests on an in-memory mock database (`mongomock-motor`), never touches real data. About 5 seconds per optimise call in the mock, which is a mock artefact.
- `scripts/verify_import.py`: read-only check of the real database.
- `scripts/setup_indexes.py`: creates indexes, reads `.env`.
- `scripts/reset_password.py`: `python scripts/reset_password.py` lists users. `python scripts/reset_password.py <user> <password>` sets a visible password (the prompt version hides typing). Creates an Admin if the user does not exist. Keep for local use only.
- `docs/VERIFICATION_CHECKLIST.md`: every box left unticked on purpose until she fills in evidence.

## 4. Frontend (built and tested in this chat)

- **Stack:** Vite + React 18 + react-router 6, no UI library. Plain CSS in `src/styles/global.css`. Vitest + Testing Library, **52 tests passing**.
- **Run (second terminal):** `cd frontend`, `npm install` (first time only), `npm run dev`. Opens at `http://localhost:5173` (port fixed with `strictPort`, because the backend's CORS allows that origin). Use `localhost`, not `127.0.0.1`.
- **API address:** `VITE_API_URL`, default `http://127.0.0.1:8000/api` (see `.env.example`).
- **Login:** the token is kept in `localStorage` under `thinksync.token`. Any 401 while signed in signs the user out with "Your session expired."

### Structure

```
frontend/src/
  api/client.js          the only code that calls the backend (token, error messages)
  auth/AuthContext.jsx   sign-in, saved session, sign-out
  auth/roles.js          nav per role, canPlan, canUpdateTasks, canAcknowledge
  hooks/useApi.js        loads a GET endpoint, reloads on filter change
  utils/format.js        dates, windows, minutes, percentages
  components/            Layout, RouteGuards, TrackDiagram, Badges, Pager, SectionSelect, PlanView, ReplanPanel
  pages/                 Login, Home, Tasks, Alerts, Health, Plans, PlanDetail, Optimize, NotAllowed, NotFound
  test/                  app.test.jsx, tasks_alerts.test.jsx, plans_health.test.jsx
```

### Screens and role behaviour

- **Home:** greeting, what the role can do, server connection check.
- **Urgent tasks:** filters (section, department, overdue only), paging, readiness shortages. Admin and department users can change status. Planner and Viewer are read-only.
- **Alerts:** filters (status, type, section). Planner and Admin can refresh. Planner, Admin and department users can acknowledge Open alerts.
- **Section health:** status counts, ranked table, filters.
- **Saved plans, Plan detail:** list, then Plan A/B/C view, deferred tasks, warnings, summary and method. Planner and Admin can replan from a Generated plan.
- **Plan a block:** Planner and Admin only. It creates a plan and opens it.
- **Paging trick:** `/alerts` and `/plans` return no totals, so the frontend asks for `limit + 1` rows to detect a next page.

### Delivered zips

- `thinksync_frontend_batch1.zip`: foundation (login, layout, route guards). **User confirmed working** (Admin and Viewer screenshots).
- `thinksync_frontend_batch2.zip`: Urgent tasks and Alerts. User reported the site running fine after copying it.
- `thinksync_frontend_batch3.zip`: Section health, Saved plans, Plan detail with Replan, Plan a block. **Delivered, not yet checked by the user in the browser.**
- `frontend/src/pages/Placeholder.jsx` is no longer used and can be deleted.

## 5. Gotchas

- Setting a task to **Completed or Cancelled** changes real data and resolves its alert. Alerts are **not** re-opened if the task is set back to Pending (not implemented).
- Swagger loses its login on page refresh (401 until she signs in again). The replan form in Swagger pre-fills example values, so keep only the fields the trigger needs.
- About 8,000 of 10,000 tasks are Critical or High, so the urgent list is huge. For a Planner the top results are all Engineering (highest overdue hours), so use the department filter.
- Planner cannot change task status (backend rule: Admin and department users only). Revisit if that is not wanted.
- Five stations have no `station_code`. Harmless.
- The README's `mongoimport` commands are generic, because the original import method is unknown.
- `reset_password.py` is for local use only. Do not deploy it.
- Production hardening not done: token in `localStorage`, simple CORS list, simulated data.

## 6. Swapping in the AI/ML optimiser (Module 2)

- **Backend swap point:** replace `rule_planner.optimize_blocks` in the single call inside `optimization_service._build_plan`. Keep the `PlanOut` response shape (`app/schemas/plan.py`): `plans[]` with labels A/B/C, `reasons`, `warnings`, `deferred_tasks`, `summary`, `method`.
- **Put the optimiser's description in `method`.** The frontend shows it under "How this plan was made". Every key in `summary` is shown automatically.
- `OptimizeRequest.objective` currently allows only `maximize_maintenance_value`. Widen it if new objectives are added, and add any new inputs to `frontend/src/pages/Optimize.jsx`.
- The plan screens need no change as long as the response shape is kept.

## 7. Open items and next steps

1. Check batch 3 in the browser: Section health, Plan a block (first run takes several seconds), Replan, and Viewer restrictions.
2. Run and record evidence for `pytest`, `python scripts/verify_import.py` and `python scripts/setup_indexes.py`, then fill in `docs/VERIFICATION_CHECKLIST.md`.
3. Optional frontend screens for endpoints that already exist: dashboard, reports, resources, blocks, traffic.
4. Final repository audit (README accuracy, `mongoimport` instructions, remove or protect local-only scripts).
5. Module 2: build the ML / CP-SAT optimiser behind the swap point in section 6, then tune the weights and thresholds in `rule_planner.py`, and ideally use a real timetable instead of historical train data.
