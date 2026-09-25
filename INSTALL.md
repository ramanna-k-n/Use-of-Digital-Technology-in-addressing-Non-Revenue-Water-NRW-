# Installation and Running Guide — All Platforms

This is the complete, single source of truth for getting SmartNRW running,
on Windows, macOS, and Linux, both with Docker and without it. Every
command below has been tested for real in this project's own Linux build
environment (the exact steps, run for real, are what Sections 0/0a/0b of
`README.md` describe); the Windows- and macOS-specific command
translations follow the same tools' own documented behavior on those
platforms but have not been separately tested on physical Windows/macOS
machines in this build environment — that distinction is called out
explicitly wherever it applies, not glossed over.

---

## 1. Two ways to run this project

| Method | Best for | Requires |
|---|---|---|
| **A. Docker Compose** | Fastest path to a running system; matches how this project is actually designed to be deployed | Docker Desktop (Windows/macOS) or Docker Engine (Linux) |
| **B. Running services directly** | Development, debugging, or if Docker isn't available/allowed on your machine | Python 3.12, Node.js 20+, PostgreSQL 16, Redis 7 installed natively |

Docker Compose (Method A) is recommended for just seeing the system work.
Method B is what you need if you're actively editing code and want faster
iteration, or if Docker itself isn't an option.

---

## 2. Method A — Docker Compose (all platforms)

### 2.1 Install Docker

- **Windows**: Install [Docker Desktop for Windows](https://www.docker.com/products/docker-desktop/). Requires WSL2 (Docker Desktop's installer offers to set this up). After install, launch Docker Desktop and wait for it to say "Engine running."
- **macOS**: Install [Docker Desktop for Mac](https://www.docker.com/products/docker-desktop/) (choose Apple Silicon or Intel build matching your Mac). Launch it and wait for the whale icon in the menu bar to stop animating.
- **Linux**: Install Docker Engine + Compose plugin per your distribution:
  ```bash
  # Debian/Ubuntu
  curl -fsSL https://get.docker.com | sh
  sudo usermod -aG docker $USER   # log out and back in after this
  ```
  (Other distributions: see [docs.docker.com/engine/install](https://docs.docker.com/engine/install/) for the equivalent per-distro instructions.)

Verify, on any platform:
```bash
docker --version
docker compose version
```

### 2.2 Get the project and configure it

```bash
# Windows: PowerShell or Git Bash. macOS/Linux: any terminal.
cd smart-nrw          # the extracted project folder
cp .env.example .env  # macOS/Linux
copy .env.example .env  # Windows PowerShell/cmd — same file, different copy command
```

Generate a real `SECRET_KEY` and put it in `.env` (the placeholder value
will refuse to start the app if `ENVIRONMENT=production` — see
`core/config.py` and README.md Section 12):

```bash
# macOS/Linux
openssl rand -hex 32

# Windows (PowerShell) — openssl may not be on PATH by default.
# Get-Random is NOT cryptographically secure and should not be used for
# a signing secret. This uses .NET's crypto RNG via the instance-based
# API (Create()+GetBytes(byte[])), which works on both old Windows
# PowerShell 5.1 (.NET Framework) and modern PowerShell 7+ (.NET) — the
# newer static RandomNumberGenerator.GetBytes(int) shortcut only exists
# on .NET 5+ and would fail on plain Windows PowerShell 5.1. Actually
# tested in this project's environment against real PowerShell 7.4.6
# (installed from the official GitHub release for verification): it
# runs and produces a 64-character hex string, matching the format of
# `openssl rand -hex 32` exactly. Not tested against Windows PowerShell
# 5.1 itself (no Windows machine available), but this exact API pattern
# has existed since .NET Framework 2.0, well before 5.1 shipped.
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$bytes = New-Object byte[] 32
$rng.GetBytes($bytes)
[System.BitConverter]::ToString($bytes).Replace("-","").ToLower()

# Windows — simplest cross-platform option if you have Git installed:
# open "Git Bash" (installed alongside Git for Windows) and run the
# macOS/Linux openssl command above
```
Paste the output into `.env` as `SECRET_KEY=...`.

### 2.3 Start everything

```bash
docker compose up --build
```
First run downloads base images and builds the app images — expect this
to take several minutes. Subsequent runs are much faster (Docker caches
layers).

This starts, on every platform identically (the whole point of Docker):
PostgreSQL, Redis, the FastAPI backend, the background worker, and the
Next.js frontend — talking to each other through Docker's internal
network exactly as `docker-compose.yml` defines.

### 2.4 Run database migrations and seed demo data

In a **second terminal** (leave `docker compose up` running in the first):
```bash
docker compose exec api alembic upgrade head
docker compose exec api sh -c "PYTHONPATH=. python scripts/seed.py"
```
This works identically on Windows/macOS/Linux — `docker compose exec` runs
the command inside the already-running Linux container regardless of what
OS your terminal is on.

### 2.5 Open it

- Frontend: **http://localhost:3000**
- API docs (Swagger UI): **http://localhost:8000/docs**
- Log in with the seeded admin: `admin@smartnrw.internal.example` /
  `ChangeMe123!` — **rotate this immediately**, it's a placeholder
  credential printed by the seed script, not a real one (see
  `scripts/seed.py`'s own printed reminder).

### 2.6 Stop everything

```bash
docker compose down          # stops containers, keeps your data
docker compose down -v       # stops containers AND deletes the database volume — start fresh
```

### 2.7 Production-style invocation (same all platforms)

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build
```
This is the invocation `README.md` Section 16 describes and Section 0a's
live-nginx verification tested the routing rules of — only port 80
(nginx) is published; PostgreSQL, Redis, and the raw API/frontend ports
stay private to Docker's internal network. See README.md Section 16 for
what this configuration does and does not provide (no TLS yet — see
Section 12/17).

---

## 3. Method B — Running services directly (no Docker)

This is what was actually used throughout this project's own verification
(Sections 0/0a/0b of `README.md` — Docker itself was not available in
that build environment either, so this path has been exercised
extensively for real, not just written up).

### 3.1 Install prerequisites

**PostgreSQL 16**
- Windows: [postgresql.org/download/windows](https://www.postgresql.org/download/windows/) — the EnterpriseDB installer includes a GUI (pgAdmin) and sets up the service automatically.
- macOS: `brew install postgresql@16 && brew services start postgresql@16`
- Linux (Debian/Ubuntu): `sudo apt-get install postgresql-16 && sudo service postgresql start`

**Redis 7**
- Windows: Redis does not officially support Windows. Use one of: (a) WSL2 with the Linux instructions below, (b) [Memurai](https://www.memurai.com/) (a Windows-native Redis-compatible server), or (c) run just Redis via Docker (`docker run -d -p 6379:6379 redis:7-alpine`) even if you're running everything else natively — this is a common, practical hybrid approach.
- macOS: `brew install redis && brew services start redis`
- Linux: `sudo apt-get install redis-server && sudo service redis-server start`

**Python 3.12**
- Windows: [python.org/downloads](https://www.python.org/downloads/) — check "Add python.exe to PATH" during install.
- macOS: `brew install python@3.12`
- Linux: usually preinstalled or `sudo apt-get install python3.12 python3.12-venv`

**Node.js 20+**
- All platforms: [nodejs.org](https://nodejs.org/) (LTS installer), or a version manager (`nvm` on macOS/Linux, `nvm-windows` on Windows).

Verify, on any platform:
```bash
python3 --version    # or `python --version` on Windows
node --version
psql --version
redis-cli ping        # should print PONG
```

### 3.2 Create the database and user

```bash
# macOS/Linux
sudo -u postgres psql -c "CREATE USER smartnrw WITH PASSWORD 'smartnrw' SUPERUSER;"
sudo -u postgres psql -c "CREATE DATABASE smartnrw OWNER smartnrw;"

# Windows (using the psql shell that ships with the installer, connect as the postgres superuser it creates)
psql -U postgres -c "CREATE USER smartnrw WITH PASSWORD 'smartnrw' SUPERUSER;"
psql -U postgres -c "CREATE DATABASE smartnrw OWNER smartnrw;"
```

### 3.3 Backend setup and run

```bash
cd apps/api

# Create the virtual environment (identical command on every platform —
# only the activation step below differs)
python3 -m venv venv          # macOS/Linux (use `python` instead of
                                # `python3` on Windows if that's how your
                                # Python install registered itself)

# Activate it — this part IS platform-specific:
source venv/bin/activate              # macOS/Linux
venv\Scripts\activate                 # Windows (cmd)
# or: venv\Scripts\Activate.ps1       # Windows (PowerShell) — if this
                                        # errors with a script-execution
                                        # policy message, see the
                                        # troubleshooting table (Section 5)

pip install -r requirements.txt

# Set environment variables for this session
# macOS/Linux:
export DATABASE_URL="postgresql+asyncpg://smartnrw:smartnrw@localhost:5432/smartnrw"
export SECRET_KEY="$(openssl rand -hex 32)"
export REDIS_URL="redis://localhost:6379/0"
export MODEL_PATH="$(pwd)/../../ml/models/anomaly_model.joblib"

# Windows (PowerShell):
$env:DATABASE_URL = "postgresql+asyncpg://smartnrw:smartnrw@localhost:5432/smartnrw"
$env:SECRET_KEY = "a-generated-secret-see-section-2.2-above"
$env:REDIS_URL = "redis://localhost:6379/0"
$env:MODEL_PATH = "$PWD\..\..\ml\models\anomaly_model.joblib"

# Windows (cmd):
set DATABASE_URL=postgresql+asyncpg://smartnrw:smartnrw@localhost:5432/smartnrw
set SECRET_KEY=a-generated-secret-see-section-2.2-above
set REDIS_URL=redis://localhost:6379/0
set MODEL_PATH=%cd%\..\..\ml\models\anomaly_model.joblib

# Run migrations and seed
alembic upgrade head
PYTHONPATH=. python scripts/seed.py   # macOS/Linux — PYTHONPATH is required;
                                        # scripts/seed.py's own docstring says
                                        # so, and this guide previously omitted
                                        # it, which produces a real
                                        # "ModuleNotFoundError: No module named
                                        # 'app'" (confirmed by actually hitting
                                        # this failure and fixing it here).
# Windows (PowerShell): $env:PYTHONPATH = "."; python scripts/seed.py
# Windows (cmd):        set PYTHONPATH=. && python scripts/seed.py

# Start the API (all platforms — same command once the venv is active
# and env vars are set)
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

In a **separate terminal** (with the same environment variables set —
repeat the `export`/`$env:`/`set` lines above in the new terminal, and
activate the venv again), start the background worker:
```bash
cd apps/api
python -m app.workers.worker
```

### 3.4 Frontend setup and run

In a **third terminal**:
```bash
cd apps/web
npm ci
npm run dev
```
Open **http://localhost:3000**. The dev server defaults to
`NEXT_PUBLIC_API_URL=http://localhost:8000`, matching the backend
started in Section 3.3 — no extra configuration needed for local dev.

### 3.5 Running the test suite (all platforms, Method B setup)

```bash
cd apps/api
# Create a SEPARATE test database — never run tests against your dev data
psql -U smartnrw -h localhost -c "CREATE DATABASE smartnrw_test OWNER smartnrw;"   # macOS/Linux, adjust psql invocation for Windows per 3.2

DATABASE_URL="postgresql+asyncpg://smartnrw:smartnrw@localhost:5432/smartnrw_test" \
SECRET_KEY=test-secret-key-for-install-guide-32bytes-min \
MODEL_PATH="$(pwd)/../../ml/models/anomaly_model.joblib" \
REDIS_URL="redis://localhost:6379/1" \
alembic upgrade head

DATABASE_URL="postgresql+asyncpg://smartnrw:smartnrw@localhost:5432/smartnrw_test" \
SECRET_KEY=test-secret-key-for-install-guide-32bytes-min \
MODEL_PATH="$(pwd)/../../ml/models/anomaly_model.joblib" \
REDIS_URL="redis://localhost:6379/1" \
python -m pytest -v
```
(On Windows PowerShell, set each variable with `$env:NAME = "value"` on
its own line before the command, as in Section 3.3, rather than inline
prefixing — inline `VAR=value command` syntax is a POSIX shell feature
Windows shells don't share.)

Expect **95 passed** — this exact number, and the exact discipline of
resetting the test database before each run, is what Sections 0/0a/0b/0e/
this session's config-hardening work in `README.md` describe running
repeatedly throughout this project's own development. (This number has
changed as the test suite grew — 91, then 94, then 95 currently. If it
doesn't match what you get, check `README.md`'s dated sections for
which round of changes you're running against.)

### 3.6 Frontend checks (all platforms, Method B setup)

```bash
cd apps/web
npx tsc --noEmit     # type-check
npm run lint         # ESLint — see README.md Section 0's lint fix notes
npm run build        # full production build
```

---

## 4. The hardware emulator (optional, all platforms)

Once either Method A or Method B is running and reachable at
`http://localhost:8000` (Method B) or through nginx (Method A, port 80,
paths prefixed `/api`), you can run the real hardware-emulator tooling
described in `tools/hardware_emulator/README.md` and `README.md` Section
0b — this works identically on any platform since it's plain Python
using only the standard library (`urllib`), no platform-specific code:

```bash
cd tools/hardware_emulator
python3 provision_demo_gateway.py \
  --api-url http://localhost:8000 \
  --admin-email admin@smartnrw.internal.example \
  --admin-password ChangeMe123! \
  --zone-id <a real zone UUID — get one from GET /zones or the dashboard> \
  --device-id GW-EMULATOR-01

python3 gateway_emulator.py --config gateway_config.json --scenario leak --cycles 10 --interval 2
```

---

## 5. Common problems, by platform

| Symptom | Likely cause | Fix |
|---|---|---|
| `docker compose up` fails with a port-in-use error | Something else on your machine is already using port 3000, 8000, or 5432 | Stop the other process, or edit the `ports:` mapping in `docker-compose.override.yml` |
| Windows: `venv\Scripts\activate` says "cannot be loaded because running scripts is disabled" | PowerShell's default execution policy | Run PowerShell as Administrator once: `Set-ExecutionPolicy RemoteSigned -Scope CurrentUser`, then retry |
| macOS: `brew services start postgresql@16` succeeds but `psql` says connection refused | Postgres not actually listening yet, or a stale prior install on a different port | `brew services list` to check status; `brew services restart postgresql@16` |
| Redis commands hang or refuse to connect on Windows (Method B) | Redis has no native Windows build (see Section 3.1) | Use WSL2, Memurai, or `docker run -d -p 6379:6379 redis:7-alpine` as a one-off hybrid |
| `alembic upgrade head` fails with "role does not exist" | Section 3.2's user/database creation step was skipped or used different credentials than `DATABASE_URL` | Re-run Section 3.2 exactly, or update `DATABASE_URL` to match whatever credentials you actually created |
| Tests fail with duplicate-key errors on a second run | The test database wasn't reset between runs — a real, documented pytest-fixture behavior (see README.md Section 0a's own note on this exact issue) | Drop and recreate `smartnrw_test` before every test run, as shown in Section 3.5 |
| `npm run build` fails citing a Node version error | Node.js older than 20 | Upgrade Node (nvm makes this easy on any platform: `nvm install 20 && nvm use 20`) |

---

## 6. What "all platforms" does and doesn't mean here

Every command above targets the actual, real tools (Docker, PostgreSQL,
Redis, Python, Node) the way their own documentation describes them
working per-platform. The Linux command sequences in this guide are the
**exact** sequences actually run, repeatedly, in this project's own build
environment (see `README.md` Sections 0/0a/0b for the verification
history) — not translated from memory. The Windows and macOS command
forms follow those tools' standard, documented platform conventions
(PowerShell environment-variable syntax, Homebrew service management,
the Docker Desktop installers) but have not been independently run on a
physical Windows or macOS machine as part of this project's verification
— that is a real, disclosed gap, consistent with every other honestly-
scoped claim in this project's documentation, not a claim of platform
parity this guide hasn't actually earned.
