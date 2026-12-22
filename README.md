# ScriptGuard

ScriptGuard is a human-in-the-loop AI pre-production assistant for screenplay analysis. It combines continuity checking, production breakdown, editable agent output, project-scoped feedback rules, local authentication, a screenplay repository, and an auditable change history.

> Portfolio project demonstrating hybrid AI-agent orchestration, strict tool calling, grounded Structured Outputs, and human-reviewed production workflows.

![Python](https://img.shields.io/badge/Python-3.12-3776AB) ![JavaScript](https://img.shields.io/badge/JavaScript-Vanilla-F7DF1E) ![SQLite](https://img.shields.io/badge/Database-SQLite-003B57) ![License](https://img.shields.io/badge/License-MIT-green)

## Features

- Upload TXT, Fountain, Markdown, PDF, or DOCX screenplays.
- Parse scenes, characters, locations, props, wardrobe, and physical states.
- Generate production breakdowns for cast, props, vehicles, SFX, stunts, animals, extras, departments, flags, and complexity.
- Detect continuity and scheduling questions with traceable evidence.
- Let humans correct breakdowns and review agent findings.
- Learn transparent, project-scoped feedback rules that users can pause or delete.
- Register and sign in with locally hashed passwords and secure session cookies.
- Save screenplays in a user-isolated project repository and reopen them later.
- Record an audit trail of saved scripts, reviews, corrections, and rule changes.
- Export a Markdown production analysis report.
- Optionally run a Responses API agent that plans and calls strict function tools, returns JSON-Schema-constrained findings, and rejects evidence not grounded in the screenplay.

## Tech stack

- Backend: Python standard library HTTP server
- Database: SQLite
- Frontend: HTML, CSS, vanilla JavaScript
- Parsing: rule-based screenplay and production entity extraction
- Documents: `pypdf` and `python-docx`
- AI mode: OpenAI Responses API, strict function calling, Structured Outputs
- Tests: Python `unittest`

## Run locally

```bash
git clone https://github.com/YOUR_USERNAME/scriptguard.git
cd scriptguard
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python server.py
```

Windows activation: `.venv\Scripts\activate`

Open <http://127.0.0.1:8765>, create an account, and load the sample screenplay.

Optional AI Agent mode:

```bash
export OPENAI_API_KEY="your-api-key"
export OPENAI_MODEL="gpt-5-mini"
python server.py
```

Without an API key, every deterministic feature continues to work and the UI clearly labels the system as rule fallback mode.

## Run tests

```bash
python -m unittest discover -s tests -v
```

## Architecture

```text
Browser UI
   ├── Authentication + Script Repository
   ├── Scene / Production Breakdown
   ├── Continuity Review + Feedback Rules
   └── Change History + Report Export
        ↓
Python HTTP API
   ├── Screenplay parser and rule engine
   ├── Human-edit enrichment layer
   └── Session and project authorization
        ↓
SQLite: users, projects, reviews, corrections, rules, activity log
```

## Deploy

The repository includes `render.yaml` for one-click Render deployment. See [DEPLOYMENT_GUIDE_CN.md](DEPLOYMENT_GUIDE_CN.md) for step-by-step Chinese instructions.

For the model, prompt, tool-calling loop, Structured Outputs, and hallucination evaluation design, see [AGENT_ARCHITECTURE_CN.md](AGENT_ARCHITECTURE_CN.md).

Resume-ready project descriptions and competency mapping are available in [RESUME_PROJECT_DESCRIPTION_CN.md](RESUME_PROJECT_DESCRIPTION_CN.md).

## Privacy and limitations

- The current analysis engine is deterministic and rule-based; it does not send screenplays to an external AI API.
- Automated findings are production questions, not authoritative production decisions.
- SQLite is appropriate for this portfolio MVP. A multi-instance production service should migrate to PostgreSQL.
- A free Render instance has an ephemeral filesystem, so saved accounts and scripts may reset. Use a persistent disk or managed database for durable data.

## License

MIT
