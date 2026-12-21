# ThinkSync frontend

React + Vite app for the ThinkSync backend. It talks only to the API; it never touches MongoDB.

## Run it

Start the backend first (`uvicorn app.main:app --reload` in the ThinkSync folder), then in a second terminal:

```
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 and sign in with a backend user.

The backend allows `http://localhost:5173` and `http://localhost:3000` by default. If you set `CORS_ORIGINS` in the backend `.env`, make sure it includes `http://localhost:5173`.
If your backend is not at `http://127.0.0.1:8000/api`, copy `.env.example` to `.env` and change `VITE_API_URL`.

## Other commands

```
npm test          # Vitest suite
npm run build     # production build in dist/
```

## Where things are

```
src/api/client.js        the only code that calls the backend (adds the login token, reads error messages)
src/auth/AuthContext.jsx sign-in, saved session, sign-out, "session expired" handling
src/auth/roles.js        which screens each role sees, and what each role can do
src/components/          layout (navigation line), route guards, sign-in diagram
src/pages/               one file per screen (all screens built)
src/hooks/useApi.js      loads a GET endpoint and reloads when filters change
src/styles/global.css    colours, type and layout
```

The login token is kept in the browser's localStorage so a refresh does not sign you out.

## Screens and API endpoints

| Screen | Endpoints |
|---|---|
| Dashboard | `GET /dashboard`, `/health-map`, `/alerts`, `/plans`, `/traffic` |
| Section health | `GET /health-map`, `/sections` |
| Block calendar | `GET /blocks` |
| Urgent tasks | `GET /tasks/urgent`, `/sections`; `PATCH /tasks/{task_id}/status` for permitted roles |
| Train traffic | `GET /traffic`, `/sections` |
| Resources | `GET /resources` |
| Plan a block | `POST /optimize`, `GET /sections` |
| Saved plans and plan details | `GET /plans`, `/plans/{plan_id}`; `POST /replan` for permitted roles |
| Reports | `GET /reports/weekly`, `/reports/monthly` |
| Alerts | `GET /alerts`; `POST /alerts/refresh` and `/alerts/{alert_id}/acknowledge` for permitted roles |
| Settings | `GET /auth/me` |

The calendar displays historical block records. If the current week has no records, it opens the latest recorded week and offers a Today button. Reports use the selected period for task, block and traffic metrics. Resource readiness is a current snapshot. CSV downloads are generated in the browser from the displayed metrics.

Settings applies the saved Dark or Light theme across the app. The Settings page does not include a user-creation form. The backend exposes `POST /auth/register` for Admin accounts.

## Swapping in the AI/ML optimiser later

The frontend does not know how plans are made. `Plan a block` only sends `POST /optimize`, and the plan screens only read the fields
of the saved plan (`plans[]` with labels A/B/C, `reasons`, `warnings`, `deferred_tasks`, `summary`, `method`).
So when the optimiser changes on the backend, keep the `PlanOut` response shape and the screens keep working:

- The "How this plan was made" box shows whatever text the backend puts in `method`. Put the ML / CP-SAT description there.
- Every key in `summary` is shown automatically, so new numbers appear without a frontend change.
- New fields are ignored until a screen is changed to show them. If the optimiser needs new inputs
  (for example a different `objective`), add them to the form in `src/pages/Optimize.jsx`.

## Deployment notes

- Set `GUEST_ACCESS_ENABLED=true` in the deployed backend environment (for example Render) to enable the "Continue as viewer" demo button, and keep it `false` locally if you prefer.
- Backend `CORS_ORIGINS` must include the deployed frontend URL; frontend `VITE_API_URL` must point to the deployed backend `/api`.
