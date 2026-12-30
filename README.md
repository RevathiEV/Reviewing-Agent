# AURA — Autonomous Unified Review Agent

AURA is a local-first code review dashboard. It connects to a GitHub repository or analyzes a code sample, uses an AI model to suggest code issues and tests, and stores review results in a local database so they can be viewed later.

This README describes what the current code does. It also calls out estimates explicitly: AURA is a student/demo project, and its risk and test numbers are not certified probabilities or instrumented coverage results.

## What AURA does

- Connects to GitHub repositories and lists the repository files.
- Reviews code and presents findings with a type, severity, line, explanation, and suggested fix when available.
- Generates test-code previews for selected files.
- Shows previous review results, issue counts, repository file information, and dashboard summaries.
- Produces a heuristic regression-risk index from code structure and any optional change history, previous issues, or measured test coverage supplied to the prediction endpoint.
- Offers an API documented by FastAPI at `/docs`.
- Can use a local Ollama model, so AI prompts and source sent to that model stay on the machine.

## What the percentages mean

It is important to explain these numbers accurately in a demo or interview:

| Display | What it currently measures | What it does not prove |
| --- | --- | --- |
| Files with Tests | Share of recognized source files matched to a test file in AURA's repository view | Executed line, branch, or statement coverage |
| Generated test estimate | A rough code-structure/test-count heuristic returned with generated test code | Test pass rate or actual coverage; generated tests are not automatically run |
| Heuristic Risk Index | Weighted score from code complexity, imports, and optional history/issue/coverage inputs | Probability that a regression will occur |
| Evidence Available | Which categories of inputs were supplied to the heuristic | Prediction accuracy or confidence calibrated against real outcomes |
| Quality Score | A rule-based score that subtracts fixed penalties for reported issue severities | A universal or independently validated measure of code quality |

To calculate real coverage, generated tests must first be written, run, and measured with a language-specific tool such as `coverage.py` or Istanbul. To claim that regression predictions are accurate, collect predictions and later confirmed regression outcomes, then evaluate them on a separate validation set. AURA does not currently do either, so its scores must be presented as estimates.

## Architecture

```text
Browser (React + TypeScript, Vite on :3000)
                 |
                 | HTTP / JSON
                 v
FastAPI backend (:8000)
  ├── review, analyze, tests, predict, repositories, GitHub, dashboard APIs
  ├── AI code reviewer and test generator
  ├── regression heuristic and action engine
  └── SQLAlchemy persistence
                 |
       ┌─────────┴─────────────┐
       v                       v
SQLite database          AI provider
                          Ollama local (free) or configured hosted API
```

The frontend is in `frontend/src`. The backend entry point is `backend/main.py`; API endpoints are in `backend/app/api/v1/endpoints`. AI and analysis logic lives in `backend/app/ai`. SQLAlchemy models and database setup are in `backend/app/db`.

### Review flow

1. The browser asks the backend for repository information and files.
2. For a repository review, the backend reads the supported source files and analyzes them one by one.
3. The AI reviewer returns findings. The backend stores the review and its analysis records in SQLite.
4. If enabled, the test generator produces test-code previews and the predictor computes a heuristic risk index.
5. The browser loads the saved review details and displays the result. Use **View Review Results** on a repository card to open the stored result.

GitHub connection is read-only in this app. A token is optional for public repositories, but can help with GitHub API rate limits and private repository access. Keep any token in the backend environment file.

## Requirements

- macOS, Linux, or Windows with a terminal
- Python 3.10 or newer (Python 3.13 has been used locally)
- Node.js 18 or newer and npm
- Git
- For free local AI: [Ollama](https://ollama.com/download) and enough disk space/RAM for the model you choose

No PostgreSQL, Redis, Docker, or paid API account is required for the local setup described below. SQLite is the default database. The AI provider can be swapped through environment settings.

## Run locally with free Ollama

Open two terminals in the project root.

### 1. Install and start the model

Install Ollama, then download the model once:

```bash
ollama run qwen2.5-coder:7b
```

Wait for the download to complete. You can enter `/bye`; Ollama keeps its local service running. The model download needs internet and several GB of disk space, but model inference does not use paid API credits.

### 2. Configure the backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Edit `backend/.env` and set these values for Ollama:

```env
OPENAI_API_KEY=ollama
OPENAI_BASE_URL=http://localhost:11434/v1
OPENAI_MODEL=qwen2.5-coder:7b
PREFERRED_AI_PROVIDER=openai
```

The variable names say “OpenAI” because AURA uses the OpenAI-compatible request format; `OPENAI_BASE_URL` points the client to Ollama. The placeholder key is local-only and is not a real credential. Do not put a real key in frontend files or commit `.env`.

Start the API from `backend`:

```bash
source .venv/bin/activate
python main.py
```

The API listens on `http://localhost:8000`. Check `http://localhost:8000/health` and open `http://localhost:8000/api/v1/models/current` to confirm the selected provider/model.

### 3. Install and start the frontend

In the second terminal, from the project root:

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:3000`. Leave both terminals running while using AURA. Stop each server with **Ctrl+C**. After changing backend Python or `.env` settings, restart the backend; Vite normally reloads frontend changes automatically.

## Using AURA

1. Open **Repositories** and choose **Add Repository**.
2. Paste a GitHub repository URL. Public repositories can be read without a token unless rate limited. For a private repository, configure a fine-grained token with read-only Contents access in `backend/.env` as `GITHUB_TOKEN`.
3. Wait for the repository card to load. Select the repository card or **View Review Results** to see the saved analysis. If there is no review yet, open the repository and use its review action.
4. Review findings by file and severity. Read the code location and explanation; AI-generated findings can be incorrect, so verify them before changing code.
5. Generated tests are previews. Read and run them in your project before treating them as protection.

## API examples

Interactive request/response documentation is at `http://localhost:8000/docs`.

Analyze a code snippet:

```bash
curl -X POST http://localhost:8000/api/v1/analyze/ \
  -H 'Content-Type: application/json' \
  -d '{"code":"def add(a, b): return a + b", "language":"python"}'
```

Request a regression-risk estimate:

```bash
curl -X POST http://localhost:8000/api/v1/predict/regression \
  -H 'Content-Type: application/json' \
  -d '{"code":"def add(a, b): return a + b", "file_path":"src/math.py"}'
```

The prediction is a heuristic, not a calibrated probability. You can provide `change_history`, `previous_issues`, and `test_coverage` inputs to include more evidence. The coverage input should come from a real coverage tool if you want it to represent executed tests.

Useful endpoints include:

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Backend health check |
| GET | `/api/v1/models/current` | Current AI provider/model settings |
| GET | `/api/v1/models/available` | Models AURA can offer in its selector |
| POST | `/api/v1/analyze/` | Analyze a code snippet |
| POST | `/api/v1/review/` | Full review of a code snippet |
| POST | `/api/v1/review/repository/{repo_id}` | Review a connected repository |
| GET | `/api/v1/repositories/` | List saved repositories |
| GET | `/api/v1/repositories/{repo_id}/details` | Load repository review summary |
| POST | `/api/v1/tests/generate` | Generate a test preview |
| POST | `/api/v1/predict/regression` | Calculate heuristic regression risk |
| GET | `/docs` | Interactive API docs |

## Configuration

`backend/.env.example` lists supported settings. Common values:

| Variable | Use |
| --- | --- |
| `OPENAI_BASE_URL` | OpenAI-compatible endpoint; set to Ollama's local URL for free local inference |
| `OPENAI_MODEL` | Model name sent to the compatible provider |
| `OPENAI_API_KEY` | Hosted provider secret, or a placeholder for local Ollama |
| `PREFERRED_AI_PROVIDER` | `openai`, `anthropic`, or `auto` in the current configuration |
| `ANTHROPIC_API_KEY` | Optional hosted Anthropic credential |
| `GITHUB_TOKEN` | Optional token for GitHub repository reads |
| `DATABASE_URL` | SQLAlchemy database URL; defaults to local SQLite |

Environment values belong in `backend/.env`, which is ignored by Git. Never paste secrets into issues, screenshots, source files, or the frontend.

## Design choices and trade-offs

- **React + TypeScript** keeps the dashboard interactive and provides typed frontend code.
- **FastAPI** gives a small Python API with input validation and generated OpenAPI docs.
- **SQLite** keeps first-run setup simple. It is suitable for local/demo use; a shared multi-user deployment needs a production database and deployment hardening.
- **Ollama** supports a no-API-billing local workflow. Small local models may be slower or less reliable than larger hosted models, and results depend on available memory and context length.
- **AI findings are advisory.** A model may miss bugs or report false positives. Findings need human review.
- **Regression scores are heuristic.** The current weighted signals are code-derived complexity (0.20), similar previous issues (0.25), recent changes (0.30), test coverage (0.15), and dependencies/imports (0.10). Missing optional evidence is excluded and the score is normalized over the weights available. The displayed evidence percentage measures input availability, not correctness.
- **Generated tests are not run automatically.** The displayed generated-test number is a structural estimate, not measured coverage.

## Troubleshooting

### Frontend stays on a spinner

Confirm both the backend (`localhost:8000`) and frontend (`localhost:3000`) terminals are running. Check `http://localhost:8000/health`, then the browser developer console and backend terminal for the failing request. If Vite reports a missing file under `node_modules/vite`, stop Vite and reinstall frontend dependencies with `npm ci` from `frontend`.

### Local AI request fails

Make sure Ollama is installed and running, the model download completed, and `backend/.env` has the `OPENAI_BASE_URL`, `OPENAI_MODEL`, and provider values shown above. Check `http://localhost:11434` is reachable locally and restart the backend after changing `.env`.

### GitHub validation works but the review is empty or slow

Repository validation only confirms that AURA can identify/read the repository. A review is a separate operation. Large repositories and local models with smaller context windows can take longer; start with a small repository or a few files and check the backend terminal for errors.

### Port already in use

Stop the old AURA server with **Ctrl+C** in its terminal before starting another copy. If it is detached, identify and stop the process listening on the relevant port rather than starting several duplicate servers.

## Questions you may be asked

**What problem does AURA solve?**  
It provides one local dashboard for repository review, findings, generated test previews, and a basic risk heuristic, so a developer can inspect those results together.

**How does the AI review work?**  
The backend sends source code to the selected AI-compatible provider and parses the response into structured findings. With the Ollama URL configured, the provider is local. The model can still make mistakes, so the findings are suggestions for a developer to verify.

**How is the risk percentage calculated?**  
It is a weighted index based on five signals: recent changes, previous severe issues, code complexity, test coverage, and dependency/import count. Available weights are normalized if some inputs are missing. It is not a probability of failure and has not been calibrated against known regression outcomes.

**Why is confidence low when I only provide code?**  
The app can inspect code-derived complexity and imports, but it does not know recent change history, prior issues, or measured test coverage. “Evidence Available” shows how many scoring input categories were supplied; it does not mean AURA has proven accuracy.

**Does 0% test coverage mean my code has no tests?**  
Not necessarily. The repository card is based on whether AURA can match source files to recognized test files. It does not run a coverage tool, and a test file may exist without covering every line. Generated-test estimates are also unverified until tests are executed with instrumentation.

**Why use Ollama instead of a paid API?**  
Ollama runs a downloaded model on the developer's computer and does not require API credits. The trade-off is local compute, disk use, and typically lower speed or capability than larger hosted models.

**What would be needed to make the predictions trustworthy?**  
Store predictions before outcomes are known, label later confirmed regressions, build a representative historical dataset, evaluate on held-out projects/time periods, measure calibration and precision/recall, and revise the model. Until then, call the score a heuristic.

**What would you improve next?**  
Run generated tests in an isolated environment, compute real per-file coverage, show parsing/provider failures clearly, and add a labeled regression dataset and evaluation report. For deployment, add authentication, access controls, safer job isolation, and a production database.

## Checks run

- Frontend production build: `npm run build`
- Python syntax compilation of the updated regression predictor and test generator: `python -m py_compile app/ai/regression_predictor.py app/ai/test_generator.py` (run from `backend`)

## License

See [LICENSE](LICENSE).
