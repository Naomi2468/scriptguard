# ScriptGuard

**Human-in-the-loop AI agent for screenplay production intelligence.**

ScriptGuard turns screenplays into structured production breakdowns and evidence-backed continuity findings. It combines deterministic parsing with an optional LLM agent, strict tool calling, schema-validated outputs, grounding checks, and human review.

[![Try the Live Demo](https://img.shields.io/badge/Try_Live_Demo-scriptguard--bz4e.onrender.com-176847?style=for-the-badge)](https://scriptguard-bz4e.onrender.com)

> Click **Try the interactive demo** to open an isolated workspace with a sample screenplay—no account required.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI-Responses_API-412991?logo=openai&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![Tests](https://img.shields.io/badge/tests-13_passing-brightgreen)
![License](https://img.shields.io/badge/license-MIT-black)

## Product highlights

- **Production breakdown** — extracts cast, props, wardrobe, vehicles, SFX, stunts, locations, departments, and scheduling flags.
- **Continuity intelligence** — surfaces scene-to-scene inconsistencies with traceable screenplay evidence.
- **Controlled agent workflow** — plans and invokes narrow tools through the OpenAI Responses API using strict function schemas.
- **Grounded outputs** — rejects unsupported claims when the cited evidence cannot be verified against the source screenplay.
- **Human-in-the-loop review** — lets users confirm, dismiss, resolve, or intentionally accept findings and correct extracted breakdown data.
- **Feedback rules** — converts approved corrections into transparent, project-scoped rules that can be paused or removed.
- **Auditable workspace** — includes authentication, a screenplay repository, saved revisions, and a complete activity history.

## Agent architecture

```text
Screenplay
    ↓
Parser + deterministic analysis
    ↓
Agent planner
    ├── inspect_production_breakdown
    └── inspect_continuity_risks
    ↓
Structured Output (JSON Schema)
    ↓
Grounding Validator
    ↓
Human Review + Feedback Rules
```

The system remains fully usable in deterministic fallback mode when no API key is configured.

## Technical design

| Layer | Implementation |
|---|---|
| Agent | OpenAI Responses API, strict tool calling, Structured Outputs |
| Backend | Python HTTP API |
| Frontend | HTML, CSS, vanilla JavaScript |
| Data | SQLite with user- and project-scoped access |
| Documents | TXT, Fountain, Markdown, PDF, DOCX |
| Quality | Grounding validation, audit trail, 12 automated tests |

## Quick start

```bash
git clone https://github.com/Naomi2468/scriptguard.git
cd scriptguard
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 server.py
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765), create an account, and load the sample screenplay from `examples/`.

### Optional AI mode

```bash
export OPENAI_API_KEY="your-api-key"
export OPENAI_MODEL="gpt-5-mini"
python3 server.py
```

Never commit API keys. Without a key, ScriptGuard automatically uses its deterministic analysis pipeline.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## Deployment

The included `render.yaml` supports deployment as a Render web service. For durable production storage, replace the local SQLite database with a managed database or persistent disk.

## Design boundaries

- Findings are production-review prompts, not authoritative production decisions.
- Grounding verifies evidence presence; human review remains the final decision layer.
- SQLite is intentionally used for this portfolio MVP and single-instance deployment.

## License

MIT
