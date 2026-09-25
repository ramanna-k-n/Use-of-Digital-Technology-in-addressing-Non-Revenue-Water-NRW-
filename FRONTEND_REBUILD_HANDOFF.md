# SmartNRW Rebuild Handoff

Date: 2026-09-25

## Current state

The backend is frozen as the frontend source of truth. The backend regression and integration suite passes 113 tests.

Verified backend contracts include:

- Canonical networks, nodes, links, and sensor mappings.
- Network graph REST API.
- Simulation lifecycle and deterministic step API.
- WNTR simulation and leak propagation.
- Persisted telemetry, NRW, AI, alerts, Redis events, and authenticated WebSocket updates.

The frontend foundation has been rebuilt around those contracts:

- New design tokens in `apps/web/app/globals.css`.
- Shared authenticated shell in `apps/web/components/app-shell/AppShell.tsx`.
- Dashboard route layout in `apps/web/app/dashboard/layout.tsx`.
- Rebuilt login, signup, password recovery, dashboard overview, and Networks page.
- Rebuilt Devices, Sensors, Alerts, and Maintenance operational surfaces with the shared shell language.
- Rebuilt NRW and AI evidence surfaces for zone history, date windows, persisted metrics, prediction history, and supported calculation results.
- Backend-driven Digital Twin in `apps/web/components/digital-twin/NetworkConsole.tsx`.
- Backend graph/simulation/WebSocket client contracts in `apps/web/lib/api.ts`.
- Global loading, error, and 404 states.

## Verified frontend commands

```powershell
Set-Location apps/web
npm install
npx tsc --noEmit
npm run build
npm run dev
```

Open `http://localhost:3000/login`.

For backend integration, start PostgreSQL and Redis, then run FastAPI with the repository environment variables. The frontend uses `NEXT_PUBLIC_API_URL`, defaulting to `http://localhost:8000`.

## Continue next

1. Add persistent network editor controls calling network node/link/mapping APIs.
2. Refine backend-generated 3D asset states and sensor/GPIO tracing.
3. Rebuild analytics, reports, administration, and system pages.
4. Add browser E2E coverage for login, network loading, simulation, WebSocket telemetry, leak, alert, and recovery.

Do not reintroduce seeded frontend networks, local telemetry timers, or frontend-owned leak/simulation state.
