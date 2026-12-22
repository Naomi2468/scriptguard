from __future__ import annotations

import json
import os
from typing import Any


SYSTEM_PROMPT = """You are ScriptGuard, a cautious film pre-production analysis agent.
Plan by selecting the available production skills. Use tool results as the source of truth.
Never invent a scene, character, prop, or event. Every finding must include a short exact
quote copied from the screenplay. Prefer uncertainty over unsupported claims. Your role is
to propose reviewable production questions, never to make irreversible decisions."""

TOOLS = [
    {
        "type": "function", "name": "inspect_production_breakdown",
        "description": "Inspect deterministic scene, cast, prop, department, and complexity extraction.",
        "strict": True,
        "parameters": {"type": "object", "properties": {"focus": {"type": "string", "enum": ["all_scenes", "high_complexity"]}}, "required": ["focus"], "additionalProperties": False},
    },
    {
        "type": "function", "name": "inspect_continuity_risks",
        "description": "Inspect deterministic continuity and scheduling findings with screenplay evidence.",
        "strict": True,
        "parameters": {"type": "object", "properties": {"severity": {"type": "string", "enum": ["all", "high_medium"]}}, "required": ["severity"], "additionalProperties": False},
    },
]

FINDING_SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "skill": {"type": "string", "enum": ["production_breakdown", "continuity"]},
                    "scene_numbers": {"type": "array", "items": {"type": "integer"}},
                    "title": {"type": "string"},
                    "detail": {"type": "string"},
                    "evidence_quote": {"type": "string"},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                },
                "required": ["skill", "scene_numbers", "title", "detail", "evidence_quote", "confidence"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["summary", "findings"],
    "additionalProperties": False,
}


def execute_skill(name: str, arguments: dict, analysis: dict) -> dict:
    if name == "inspect_production_breakdown":
        scenes = analysis.get("scenes", [])
        if arguments.get("focus") == "high_complexity":
            scenes = [scene for scene in scenes if scene.get("breakdown", {}).get("complexity") == "High"]
        return {"scenes": [{k: scene[k] for k in ("number", "heading", "body", "breakdown")} for scene in scenes]}
    if name == "inspect_continuity_risks":
        risks = analysis.get("risks", [])
        if arguments.get("severity") == "high_medium":
            risks = [risk for risk in risks if risk.get("severity") in {"high", "medium"}]
        return {"risks": risks}
    raise ValueError(f"Unknown agent skill: {name}")


def validate_grounding(result: dict, screenplay: str) -> dict:
    accepted, rejected = [], []
    normalized = " ".join(screenplay.split()).lower()
    for finding in result.get("findings", []):
        quote = " ".join(str(finding.get("evidence_quote", "")).split())
        grounded = len(quote) >= 4 and quote.lower() in normalized
        finding = {**finding, "grounded": grounded}
        (accepted if grounded else rejected).append(finding)
    total = len(accepted) + len(rejected)
    return {
        "summary": result.get("summary", ""), "findings": accepted,
        "rejected_findings": rejected,
        "evaluation": {
            "total_generated": total, "grounded_findings": len(accepted),
            "rejected_ungrounded": len(rejected),
            "evidence_coverage": round(len(accepted) / total, 3) if total else 1.0,
        },
    }


def run_agent(screenplay: str, analysis: dict, client: Any = None, model: str | None = None) -> dict:
    model = model or os.environ.get("OPENAI_MODEL", "gpt-5-mini")
    if client is None:
        from openai import OpenAI
        client = OpenAI()
    user_input = [{"role": "user", "content": f"Analyze this screenplay using the appropriate skills.\n\n{screenplay}"}]
    planning = client.responses.create(
        model=model, instructions=SYSTEM_PROMPT, input=user_input, tools=TOOLS,
        tool_choice="required", parallel_tool_calls=True,
    )
    conversation = user_input + list(planning.output)
    selected_skills = []
    for item in planning.output:
        if getattr(item, "type", None) != "function_call":
            continue
        arguments = json.loads(item.arguments)
        output = execute_skill(item.name, arguments, analysis)
        selected_skills.append(item.name)
        conversation.append({"type": "function_call_output", "call_id": item.call_id, "output": json.dumps(output)})
    final = client.responses.create(
        model=model, instructions=SYSTEM_PROMPT,
        input=conversation,
        text={"format": {"type": "json_schema", "name": "scriptguard_analysis", "strict": True, "schema": FINDING_SCHEMA}},
    )
    grounded = validate_grounding(json.loads(final.output_text), screenplay)
    grounded.update({"model": model, "selected_skills": selected_skills, "status": "completed"})
    return grounded


def agent_status() -> dict:
    return {"enabled": bool(os.environ.get("OPENAI_API_KEY")), "model": os.environ.get("OPENAI_MODEL", "gpt-5-mini")}
