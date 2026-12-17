# How to Run on Windows

This guide runs the SLT business sales chat app on a Windows 10 or Windows 11 computer. Run every command in **PowerShell** from the repo root unless a step says otherwise. For the tests and the test cases see [docs/how_to_run_and_test.md](docs/how_to_run_and_test.md).

The app has four parts:

- the React web app
- the FastAPI API
- a PostgreSQL database with pgvector
- Nginx

Answers come from the Gemini API. So you need a Gemini API key (`GOOGLE_API_KEY`) from Google AI Studio.

## 1. Install the tools

| Tool | Needed for | Install command |
| --- | --- | --- |
| Git | Both ways | `winget install Git.Git` |
| Docker Desktop | Both ways | `winget install Docker.DockerDesktop` |
| Python 3.12 | Way B | `winget install Python.Python.3.12` |
| uv | Way B | `winget install astral-sh.uv` |
| Node.js 24 | Way B | Download the Node.js 24 LTS installer from https://nodejs.org |

After the installs:

1. Close PowerShell and open it again, so it finds the new commands.
2. Open Docker Desktop once. If it asks to install or update WSL 2, accept and restart Windows. Wait until it shows **Engine running**.

Get the code:

```powershell
git clone <repository URL> slt_sales_chat_web_app
cd slt_sales_chat_web_app
```

## 2. Make the .env

```powershell
Copy-Item sample.env .env
notepad .env
```

Change these lines. Make each random value with `[guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')`.

```dotenv
POSTGRES_PASSWORD=<random value>
JWT_SECRET=<another random value>
GOOGLE_API_KEY=<your Gemini API key>

# Local run over http://
COOKIE_SECURE=false
EMAIL_PROVIDER=console
```

Without `COOKIE_SECURE=false` the browser does not keep the login on `http://`. With `EMAIL_PROVIDER=console` the password reset link is written to the API log, not sent by email.

## 3. Way A: run everything with Docker (recommended)

Also set `APP_URL=http://localhost:8040` in `.env`. Then:

```powershell
docker compose up -d --build
docker compose exec api python -m slt_chat_api create-admin admin@example.lk
```

The second command asks for the admin password (10 to 72 characters). Open http://localhost:8040 and log in.

| Task | Command |
| --- | --- |
| See the containers | `docker compose ps` |
| Read the API logs | `docker compose logs -f api` |
| Stop the app (keep the data) | `docker compose down` |
| Stop and delete all data | `docker compose down -v` |

## 4. Way B: run the API and the web app on your computer

The database still runs in Docker. Add these lines to `.env` (use your `POSTGRES_PASSWORD`):

```dotenv
DATABASE_URL=postgresql+psycopg://slt_chat:<POSTGRES_PASSWORD>@localhost:5432/slt_chat
APP_URL=http://localhost:3000
```

**Window 1: the database on localhost:5432**

```powershell
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d db
```

**Window 2: the API on http://localhost:8000**

```powershell
cd backend
uv sync
uv run python -m slt_chat_api create-admin admin@example.lk     # once
uv run python -m slt_chat_api
```

**Window 3: the web app on http://localhost:3000**

```powershell
cd web
npm install
npm run dev
```

Open http://localhost:3000. The API docs are at http://localhost:8000/api/docs.

Load the sample price list (or use the Knowledge base page):

```powershell
cd backend
uv run python -m slt_chat_api load-file ..\samples\sample_fibre_business_packages.md
```

## 5. Run the checks

The tests use SQLite and need no API key.

```powershell
cd backend
uv run pytest -q
uv run ruff check
cd ..\web
npm run build
```

## 6. Problems and fixes

| Problem | Fix |
| --- | --- |
| `npm : running scripts is disabled on this system` | Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once. Then open PowerShell again. |
| `error during connect` or `docker daemon is not running` | Start Docker Desktop and wait for **Engine running**. |
| You log in but go back to the login page | Set `COOKIE_SECURE=false` in `.env` and restart the API. |
| Port 5432 is already in use | Another PostgreSQL runs on your computer. Stop it in **Services** (`services.msc`), or change the port in `docker-compose.dev.yml` and in `DATABASE_URL`. |
| The chat answers with an error | Check `GOOGLE_API_KEY` in `.env`, and the API logs. |
