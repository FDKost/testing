# 🎓 EduSolver

**Autonomous assignment solver** — automatically fetches, analyzes, solves, and submits
web-based programming tasks.

Built on **LangGraph + LangChain**, uses **Playwright** for browser automation and
**GitHub API** for repository management.

---

## Architecture

```
START
  │
  ▼
┌─────────────┐   Playwright        ┌───────────────────────────┐
│  open_page  │ ─────────────────►  │  BrowserHandler           │
│  (Node 1)   │                     │  · goto(url)              │
└─────────────┘                     │  · login_if_needed()      │
  │                                 │  · extract_task_text()    │
  ▼                                 └───────────────────────────┘
┌─────────────┐   LLM (structured output)
│   analyze   │ ─── _AnalysisOutput + _PlanOutput
│  (Node 2)   │    → task_type, Requirements, ExecutionPlan
└─────────────┘
  │
  ▼
┌──────────────┐  LLM (structured output)
│   generate   │ ── _CodeOutput → GeneratedFile[]
│  (Node 3)    │   · writes files to ./solution/
└──────────────┘
  │
  ▼
┌───────────────┐  node / eslint / tsc / npm test
│   validate    │
│  (Node 4)     │
└───────────────┘
  │
  ├─ errors + attempts remaining ──► ┌───────────┐
  │                                  │    fix    │  LLM self-heal
  │                                  │ (Node 5)  │ ──► back to validate
  │                                  └───────────┘
  │
  ▼ (passed or max attempts reached)
┌──────────┐   GitHub API + git CLI
│   push   │ ── init → commit → create repo → push
│ (Node 6) │
└──────────┘
  │
  ▼
┌────────┐   Playwright
│ submit │ ── goto(url) → select type → fill URL → click submit
│(Node 7)│
└────────┘
  │
  ▼
 END
```

### Components

| Component      | File                            | Role                               |
| -------------- | ------------------------------- | ---------------------------------- |
| BrowserHandler | `core/browser/handler.py`       | Playwright: navigation, auth       |
| TaskAnalyzer   | `runner/analyzer.py`            | LLM: task analysis, plan           |
| CodeGenerator  | `runner/codegen.py`             | LLM: code generation, self-fix     |
| CodeValidator  | `runner/validator.py`           | node/eslint/tsc/test               |
| GitHandler     | `core/vcs/git_handler.py`       | git + GitHub API                   |
| Submitter      | `runner/submitter.py`           | Playwright: answer submission      |
| Graph          | `pipeline/graph.py`             | LangGraph StateGraph + edges       |
| RunState       | `models/state.py`               | Pydantic state + checkpointing     |
| Settings       | `env/settings.py`               | pydantic-settings + .env           |

---

## Quick Start

### 1. Clone & configure

```bash
git clone https://github.com/your-org/edu-solver.git
cd edu-solver
cp .env.example .env
# Fill in .env with your keys
```

### 2. Install dependencies

```bash
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium --with-deps
```

### 3. Run

```bash
python run.py --task-url "https://brojs.ru/assignments/123"

# With verbose logging
python run.py --task-url "https://brojs.ru/assignments/123" --verbose

# Save state to JSON
python run.py --task-url "https://brojs.ru/assignments/123" --save result.json
```

---

## Docker

```bash
# Build
docker build -t edu-solver .

# Run
docker run --env-file .env edu-solver --task-url "https://brojs.ru/assignments/123"

# docker-compose
TASK_URL="https://brojs.ru/assignments/123" docker-compose up
```

---

## Configuration (.env)

| Variable               | Required | Description                                    |
| ---------------------- | -------- | ---------------------------------------------- |
| `OPENAI_API_KEY`       | ✅        | OpenAI API key                                 |
| `LLM_MODEL`            | —        | Model (default: `gpt-oss-20b`)                 |
| `GITHUB_TOKEN`         | ✅        | Personal Access Token (scope: `repo`)          |
| `GITHUB_USERNAME`      | ✅        | GitHub login                                   |
| `GITHUB_EMAIL`         | ✅        | Email for git commits                          |
| `BROJS_LOGIN`          | —        | Platform email (if auth required)              |
| `BROJS_PASSWORD`       | —        | Platform password                              |
| `PLAYWRIGHT_HEADLESS`  | —        | `true` / `false` (default: `true`)             |
| `MAX_RETRIES`          | —        | Max retries on failure (default: 5)            |
| `MAX_FIX_ATTEMPTS`     | —        | Max self-heal iterations (default: 3)          |
| `LANGCHAIN_TRACING_V2` | —        | `true` to enable LangSmith tracing             |

---

## Tests

```bash
pytest tests/ -v
```

---

## Project Structure

```
edu-solver/
├── run.py                      # CLI entrypoint
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── .env.example
├── core/
│   ├── browser/
│   │   └── handler.py          # Playwright wrapper
│   ├── vcs/
│   │   └── git_handler.py      # git + GitHub API
│   ├── llm/
│   │   └── factory.py          # LLM + chain factory
│   └── logging.py              # Structured + streaming logs
├── runner/
│   ├── analyzer.py             # LLM task analysis
│   ├── codegen.py              # LLM code generation + fix
│   ├── validator.py            # node/eslint/tsc/test
│   └── submitter.py            # Playwright submission
├── pipeline/
│   └── graph.py                # LangGraph StateGraph
├── models/
│   └── state.py                # RunState (Pydantic v2)
├── env/
│   └── settings.py             # pydantic-settings
└── tests/
    └── test_state.py
```

---

## Self-Healing Loop

```
generate
    │
    ▼
validate ──(errors + attempts < max)──► fix
    │                                     │
    │◄────────────────────────────────────┘
    │
    ▼ (passed OR max attempts reached)
push
```

The solver auto-fixes validation errors via LLM up to `MAX_FIX_ATTEMPTS` times,
then pushes the best version available.

---

## Observability

Enable LangSmith for visual tracing of all LLM calls:

```
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=ls__your_key
LANGCHAIN_PROJECT=edu-solver
```

Or get a JSON log of all steps:

```bash
python run.py --task-url "..." --save state.json
cat state.json | jq '.logs[] | select(.level=="error")'
```
