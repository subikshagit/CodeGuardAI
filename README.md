# CodeGuard AI

CodeGuard AI is a local-development code review and algorithm analysis platform. It has a React/TypeScript frontend, a FastAPI backend, and SQLite storage. Static analysis runs on the backend. Optional AI features use the Groq or Gemini provider configured by the administrator.

## What the application does

- Accepts code pasted into the editor or uploaded as `.py`, `.js`, `.ts`, `.tsx`, or `.java`.
- Runs static code checks. Python uses AST-based checks plus Ruff and Bandit when those tools are available; JavaScript, TypeScript, and Java use heuristic checks.
- Estimates time and auxiliary-space complexity and identifies algorithm patterns. Python is analyzed with its AST; other supported languages use conservative syntax-pattern analysis.
- Optionally sends submitted code and findings to the configured AI provider for a review summary and suggestions. This is opt-in for each code review.
- Provides a separate **Complexity analysis** page for examining time/space estimates, best/average/worst cases, confidence, patterns, and analysis limitations.
- Provides **Code strategies**, which asks the configured AI provider for brute-force, better, and optimal solution variants and returns static complexity estimates for the generated code.
- Stores completed code reviews in SQLite so users can view review history and reports.
- Provides administrator pages for user management, review monitoring, AI settings, and registration settings.

> **Privacy and accuracy:** Static analysis does not execute submitted code or measure runtime. AI review and code generation send the relevant code/task to the configured external provider. Complexity estimates are not guarantees; opaque calls, database work, data-dependent behavior, and missing input assumptions can limit what can be inferred. Review generated code before using it.

## How the project is organized

```text
codeguard-ai/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app and review/complexity endpoints
│   │   ├── analyzers.py         # Static code-quality and security analysis
│   │   ├── complexity.py        # Time/space estimates and pattern detection
│   │   ├── code_generation.py   # Authenticated AI code-generation endpoint
│   │   ├── llm.py               # AI code-review provider integration
│   │   ├── schemas.py           # Request and response validation models
│   │   ├── storage.py           # SQLite review-history storage
│   │   ├── user_store.py        # SQLite user storage
│   │   ├── auth*.py             # Login, JWT authentication, and permissions
│   │   ├── admin_routes.py      # Administrator API routes
│   │   └── system_settings.py   # Saved AI and platform settings
│   ├── tests/                   # Backend tests
│   ├── requirements.txt
│   └── .env.example             # Backend environment-variable template
└── frontend/
    ├── src/
    │   ├── App.tsx              # React pages, navigation, and API calls
    │   ├── reviewReport.ts      # Review report formatting/download
    │   └── styles.css           # Dark dashboard styles
    ├── package.json
    └── .env.example             # Frontend API URL template
```

## Prepare and push the project to GitHub

Before publishing, check that `.env` files, API keys, SQLite databases, virtual environments, installed packages, and build output are not staged. The root `.gitignore` excludes these local files while allowing the safe `.env.example` templates. Never place a real provider key or JWT secret in a README, source file, or example template.

This workspace may not already have a Git repository initialized. From the project root, create an **empty** repository on GitHub (do not pre-create a README or license), then run:

```powershell
git init
git add .
git status --short
```

Review the staged paths. Confirm that `backend/.env`, `frontend/.env`, database files, `.venv`, `node_modules`, and `dist` are not listed. If any private value appears in a file that Git tracks, remove it before committing; adding a file to `.gitignore` does not untrack a file already committed.

After confirming the staged files are safe, replace the example remote with your GitHub repository URL:

```powershell
git commit -m "Initial CodeGuard AI project"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
git push -u origin main
```

If Git is already initialized, do not run `git init` again; check `git status` and `git remote -v`, then add the correct remote if needed. If a secret was ever committed or pushed, removing it in a later commit is not enough: revoke/rotate it and remove it from Git history before sharing the repository.

### Set up after cloning from GitHub

Clone the repository and enter its folder:

```powershell
git clone https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
cd YOUR-REPOSITORY
```

Then follow **Run the application on Windows** below. Create your own `backend/.env` and `frontend/.env` from the checked-in example files, set a private JWT secret, and add your own AI provider key only if you need AI features. The local `.env` files and database are intentionally not shared through GitHub.

## How a code review works

1. The frontend sends the code, language, filename, and AI opt-in setting to `POST /api/reviews`.
2. The backend checks the configured maximum code size and runs static analysis. It computes complexity estimates separately from AI review.
3. If the user enabled AI suggestions and the administrator enabled AI, the backend sends the code and existing findings to the selected provider. Otherwise, the review remains static.
4. The backend returns findings, the quality score, AI summary (if requested), and `complexity_analysis`.
5. The backend saves the response in SQLite against the authenticated user. Review history and saved review details read the stored result.

Complexity analysis is available without creating a review-history entry via `POST /api/complexity`. The **Complexity analysis** page lets you edit code and run this endpoint directly. If a file has multiple functions, case estimates are presented per function because the application cannot assume which function is the entry point or how often functions call one another.

The **Code strategies** page sends a task description and optional starter code to `POST /api/code-generation`. The backend asks the configured provider for exactly three variants, validates the response, and statically analyzes each variant before returning it. AI output may be incorrect; it is not compiled, executed, or guaranteed to be optimal.

## Requirements

- Windows with PowerShell (commands below use PowerShell syntax).
- Python 3.10 or newer.
- Node.js 20 or newer and npm.
- A Groq or Gemini API key only for AI review and code generation. Static analysis works without an AI key.

## Run the application on Windows

Open **two PowerShell terminals** in the project root. Keep the backend running in the first terminal and the frontend running in the second.

### 1. Configure and run the backend

Run these commands in the first terminal, starting in the project root:

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install email-validator
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Open `backend/.env` in your editor:

- Set `JWT_SECRET_KEY` to a private random value of at least 32 characters. To generate one, run `python -c "import secrets; print(secrets.token_hex(32))"` in the activated backend terminal, then paste the output into the file.
- For AI features, set the API key for the provider you intend to use (`GROQ_API_KEY` or `GEMINI_API_KEY`). Do not put provider keys in the frontend or commit them.
- Keep any existing `.env` file and its values; only copy `.env.example` if `.env` does not already exist.

Start the backend from the `backend` directory:

```powershell
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Keep this terminal open. The API root is [http://127.0.0.1:8000](http://127.0.0.1:8000), health check is [http://127.0.0.1:8000/api/health](http://127.0.0.1:8000/api/health), and interactive API documentation is [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

The backend reads environment settings from `backend/.env`. The default SQLite database path is relative to the backend working directory, so run Uvicorn from `backend`. If port 8000 is already in use, stop the other backend process or choose another port and update `frontend/.env` to match; do not launch multiple servers on the same port.

### 2. Run the frontend

In the second terminal, start from the project root:

```powershell
cd frontend
if (!(Test-Path .env)) { Copy-Item .env.example .env }
npm install
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). The frontend's `VITE_API_URL` should be `http://127.0.0.1:8000`, which is the default in `frontend/.env.example`. Restart Vite after changing its `.env` file.

### 3. Sign in

Create a regular account using **Create account** in the application, then sign in. To create an administrator, open another terminal, activate the backend environment, and run:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m app.create_admin
```

Follow the prompts. Use an email address not already registered and a password of at least 12 characters. This command creates a new administrator; it does not promote an existing user.

## Configure and use AI features

1. Add your provider API key to `backend/.env` and restart the backend if you changed the key.
2. Sign in as an administrator and open **System settings**.
3. Select Groq or Gemini, choose a model, enable AI review, use **Test AI Connection**, and **Save Settings**.
4. For a code review, open **Code review** and switch **AI suggestions** to **ON** before running the review. AI use is optional for every review.
5. For algorithm solutions, open **Code strategies**, describe the task, select a language, optionally provide starter code, and choose **Generate strategies**.

Saved system settings in SQLite override the default provider, model, AI-enabled, and code-size values from `.env`. Provider keys remain in the backend environment and are never returned to the frontend. A provider API key may incur usage charges or quota consumption.

## Workspace pages

- **Code review:** paste or upload source code; view findings, quality score, and optional AI summary. Complexity results are included with the review.
- **Complexity analysis:** analyze a code sample independently and inspect per-function best, average, and worst time estimates, auxiliary space, detected patterns, confidence, and limitations.
- **Code strategies:** compare AI-generated brute-force, better, and optimal approaches. Each variant includes code, explanation, tradeoffs, assumptions, and an independent static complexity estimate.
- **Review history:** search and filter saved reviews, open details, and download a text report.
- **Admin dashboard:** inspect platform usage, manage users, monitor reviews, and change system settings.

## API overview

All review, complexity, code-generation, and administrator endpoints require a bearer token. Registration, login, and health are public. Administrator endpoints additionally require an administrator account.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Check backend status. |
| POST | `/api/auth/register` | Register a regular user. |
| POST | `/api/auth/login` | Sign in and receive a bearer token. |
| GET | `/api/auth/me` | Get the current user. |
| POST | `/api/reviews` | Run and save a code review, including complexity results. |
| GET | `/api/reviews` | List the signed-in user's recent reviews. |
| GET | `/api/reviews/{id}` | Read a saved review. |
| POST | `/api/complexity` | Analyze code complexity without saving a review. |
| POST | `/api/code-generation` | Generate brute-force, better, and optimal variants. |
| GET | `/api/admin/settings` | Read administrator system settings. |
| PUT | `/api/admin/settings` | Save administrator system settings. |
| POST | `/api/admin/settings/test` | Test the selected AI provider and model. |
| GET | `/api/admin/stats` | Read platform statistics. |
| GET | `/api/admin/users` | List users (administrator only). |
| GET | `/api/admin/reviews` | Monitor reviews (administrator only). |

Example request for a static review:

```json
{
  "code": "def total(values):\n    return sum(values)\n",
  "language": "python",
  "filename": "example.py",
  "include_ai": false
}
```

Example request for complexity analysis:

```json
{
  "code": "def total(values):\n    return sum(values)\n",
  "language": "python"
}
```

Code generation accepts a task and optional existing code:

```json
{
  "goal": "Return the two indices whose values add up to the target.",
  "source_code": "",
  "language": "python"
}
```

The code-generation response contains three variants (`brute_force`, `better`, and `optimal`). Each includes generated code and an independently calculated static complexity analysis.

## Run tests and build

Run backend tests and lint from the `backend` directory with the virtual environment activated:

```powershell
python -m unittest discover -s tests -v
python -m ruff check app tests --select F --no-cache
```

Build the frontend from the `frontend` directory:

```powershell
npm run build
```

## Troubleshooting

- **Port 8000 is unavailable:** another process is already listening on that port. Stop that specific backend process before starting another instance.
- **Git warns that LF will be replaced by CRLF in `.venv` or `site-packages`:** the line-ending message alone is informational, but a virtual-environment file should not be staged. Run Git commands from the project root and check `git rev-parse --show-toplevel`; it should print the project folder. Confirm `.venv`, `.env`, databases, `node_modules`, and `dist` are ignored before committing.
- **The frontend cannot reach the API:** confirm the backend is running, `frontend/.env` has the correct `VITE_API_URL`, and `CORS_ORIGINS` in `backend/.env` includes the frontend origin.
- **AI says the key is missing:** check the relevant provider key in `backend/.env`, ensure the backend was started from the `backend` directory, and restart after changing environment variables.
- **AI request returns a provider error:** check the selected provider/model in **System settings**, key permissions, provider quota, and **Test AI Connection**.
- **Complexity is `Unknown`:** the analyzer could not infer a bound from the visible code. Check the function-level details and limitations; external calls, dynamic bounds, and cross-function call paths may need assumptions the analyzer does not have.
- **Scanner findings are missing:** confirm Ruff and Bandit are installed in the activated backend environment. Scanner errors do not prevent the core API from starting.

## Limitations

This is a local-development MVP, not a production-hardened service. Submitted code is not executed. Complexity results are static estimates rather than measured runtime; non-Python analysis uses supported syntax patterns rather than full compiler parsing. Database and other external service costs cannot generally be inferred from source alone. AI-generated code and AI reviews may be incorrect. Review and test generated code before use. Back up the SQLite database before migrations, and keep `.env` files and database contents private.
