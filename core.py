from __future__ import annotations

import re
import hashlib
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from typing import Iterable


SCENE_HEADING = re.compile(
    r"^(?P<prefix>INT\.?/EXT\.?|EXT\.?/INT\.?|INT\.?|EXT\.?)\s+"
    r"(?P<location>.+?)(?:\s+-\s+(?P<time>DAY|NIGHT|MORNING|EVENING|LATER|CONTINUOUS|SAME))?$",
    re.IGNORECASE,
)

CHARACTER_CUE = re.compile(r"^[A-Z][A-Z0-9 .'-]{1,28}(?:\s*\([^)]*\))?$")

PROP_WORDS = {
    "phone", "bag", "backpack", "book", "bottle", "camera", "coffee", "cup",
    "envelope", "folder", "glasses", "gun", "key", "keys", "knife", "laptop",
    "letter", "necklace", "notebook", "photo", "ring", "tablet", "umbrella", "wallet",
}

BREAKDOWN_TERMS = {
    "wardrobe": {"shirt", "jacket", "coat", "dress", "uniform", "suit", "hat", "shoes", "costume"},
    "vehicles": {"car", "taxi", "truck", "motorcycle", "bike", "bicycle", "bus", "train", "boat", "ambulance"},
    "animals": {"dog", "cat", "horse", "bird", "snake", "animal"},
    "sfx": {"rain", "snow", "smoke", "fire", "explosion", "fog", "wind", "blood", "broken glass"},
    "stunts": {"fight", "falls", "falling", "crash", "chase", "jumps", "running", "gunshot", "stunt"},
    "extras": {"crowd", "pedestrians", "passengers", "students", "guests", "reporters", "soldiers"},
}

DEPARTMENT_MAP = {
    "cast": "Cast", "props": "Props", "wardrobe": "Wardrobe",
    "vehicles": "Transportation", "animals": "Animal Handling",
    "sfx": "Special Effects", "stunts": "Stunts", "extras": "Background Casting",
}

STATE_PATTERNS = [
    ("wearing", re.compile(r"\bwear(?:s|ing)?\s+(?:a|an|the)?\s*([a-z][a-z -]{2,35})", re.I)),
    ("holding", re.compile(r"\b(?:holds?|holding|carries|carrying|grabs?|takes?)\s+(?:a|an|the)?\s*([a-z][a-z -]{2,35})", re.I)),
    ("injury", re.compile(r"\b(?:bleeding|bruised|injured|bandaged|limping|wounded)\b", re.I)),
    ("condition", re.compile(r"\b(?:wet|soaked|dirty|stained|torn|broken)\b", re.I)),
]


@dataclass
class Scene:
    number: int
    heading: str
    interior_exterior: str
    location: str
    time_of_day: str
    body: str
    characters: list[str] = field(default_factory=list)
    props: list[str] = field(default_factory=list)
    states: list[dict] = field(default_factory=list)
    breakdown: dict = field(default_factory=dict)


@dataclass
class Risk:
    id: str
    severity: str
    category: str
    title: str
    detail: str
    scene_numbers: list[int]
    question: str
    evidence: list[str]


def _clean_character_cue(line: str) -> str:
    return re.sub(r"\s*\([^)]*\)\s*$", "", line.strip()).title()


def _looks_like_character(line: str, next_line: str) -> bool:
    stripped = line.strip()
    if not CHARACTER_CUE.fullmatch(stripped):
        return False
    if SCENE_HEADING.match(stripped):
        return False
    blocked = {"CUT TO", "FADE IN", "FADE OUT", "CONTINUED", "THE END", "TITLE CARD"}
    if stripped.rstrip(":") in blocked:
        return False
    return bool(next_line.strip()) and not next_line.lstrip().startswith("(")


def parse_scenes(text: str) -> list[Scene]:
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    global_characters: list[str] = []
    for idx, line in enumerate(lines):
        next_nonempty = next((candidate for candidate in lines[idx + 1 :] if candidate.strip()), "")
        if _looks_like_character(line, next_nonempty):
            character = _clean_character_cue(line)
            if character not in global_characters:
                global_characters.append(character)
    headings: list[tuple[int, re.Match[str]]] = []
    for idx, line in enumerate(lines):
        match = SCENE_HEADING.match(line.strip())
        if match:
            headings.append((idx, match))

    if not headings:
        body = "\n".join(lines).strip()
        if not body:
            return []
        return [Scene(1, "UNSPECIFIED SCENE", "", "Unspecified", "Unspecified", body)]

    scenes: list[Scene] = []
    for position, (start, match) in enumerate(headings):
        end = headings[position + 1][0] if position + 1 < len(headings) else len(lines)
        body_lines = lines[start + 1 : end]
        characters: list[str] = []
        for i, line in enumerate(body_lines):
            next_line = next((candidate for candidate in body_lines[i + 1 :] if candidate.strip()), "")
            if _looks_like_character(line, next_line):
                character = _clean_character_cue(line)
                if character not in characters:
                    characters.append(character)

        body = "\n".join(body_lines).strip()
        for character in global_characters:
            if character not in characters and re.search(rf"\b{re.escape(character)}\b", body, re.I):
                characters.append(character)
        lowered_words = re.findall(r"[a-zA-Z']+", body.lower())
        props = sorted({word for word in lowered_words if word in PROP_WORDS})
        states = _extract_states(body, characters)
        breakdown = _build_breakdown(body, characters, props, match.group("prefix"), match.group("time"))
        scenes.append(
            Scene(
                number=position + 1,
                heading=lines[start].strip(),
                interior_exterior=match.group("prefix").upper().rstrip("."),
                location=match.group("location").strip().title(),
                time_of_day=(match.group("time") or "UNSPECIFIED").title(),
                body=body,
                characters=characters,
                props=props,
                states=states,
                breakdown=breakdown,
            )
        )
    return scenes


def _find_terms(body: str, terms: set[str]) -> list[str]:
    return sorted(term for term in terms if re.search(rf"\b{re.escape(term)}\b", body, re.I))


def _build_breakdown(body: str, characters: list[str], props: list[str], prefix: str, time_value: str | None) -> dict:
    elements = {"cast": characters, "props": props}
    for category, terms in BREAKDOWN_TERMS.items():
        elements[category] = _find_terms(body, terms)
    departments = [DEPARTMENT_MAP[key] for key, values in elements.items() if values]
    flags = []
    prefix_upper = prefix.upper()
    time_upper = (time_value or "").upper()
    if "EXT" in prefix_upper:
        flags.append("Exterior")
    if time_upper == "NIGHT":
        flags.append("Night shoot")
    if elements["sfx"]:
        flags.append("Practical effects")
    if elements["stunts"]:
        flags.append("Stunt coordination")
    if elements["vehicles"]:
        flags.append("Picture vehicles")
    if elements["animals"]:
        flags.append("Animal handling")
    if elements["extras"]:
        flags.append("Background performers")
    score = len(departments) + len(flags) + len(characters) // 3
    complexity = "High" if score >= 8 or elements["stunts"] else "Medium" if score >= 5 else "Low"
    return {"elements": elements, "departments": departments, "flags": flags, "complexity": complexity}


def _extract_states(body: str, characters: list[str]) -> list[dict]:
    states: list[dict] = []
    sentences = re.split(r"(?<=[.!?])\s+|\n+", body)
    for sentence in sentences:
        if not sentence.strip():
            continue
        owners = [name for name in characters if re.search(rf"\b{re.escape(name)}\b", sentence, re.I)]
        owner = owners[0] if owners else "Scene"
        for kind, pattern in STATE_PATTERNS:
            for match in pattern.finditer(sentence):
                value = match.group(1).strip() if match.lastindex else match.group(0).strip()
                value = re.split(r"[,.;]|\b(?:and|while|as)\b", value, maxsplit=1)[0].strip()
                states.append({"owner": owner, "kind": kind, "value": value, "evidence": sentence.strip()})
    return states


def detect_risks(scenes: list[Scene]) -> list[Risk]:
    risks: list[Risk] = []
    risk_counter = 1

    # Missing time-of-day weakens scheduling and continuity.
    for scene in scenes:
        if scene.time_of_day == "Unspecified":
            risks.append(Risk(
                id=f"R{risk_counter:03d}", severity="medium", category="scheduling",
                title=f"Scene {scene.number} has no time of day",
                detail="The scene heading does not specify DAY, NIGHT, or another time marker.",
                scene_numbers=[scene.number],
                question="What time of day should production plan for this scene?",
                evidence=[scene.heading],
            ))
            risk_counter += 1

    # Character state carry-over: state introduced and then the same character reappears without resolution.
    last_state: dict[tuple[str, str], tuple[Scene, dict]] = {}
    for scene in scenes:
        current_keys = set()
        for state in scene.states:
            if state["owner"] == "Scene":
                continue
            key = (state["owner"], state["kind"])
            current_keys.add(key)
            if key in last_state:
                prior_scene, prior_state = last_state[key]
                if prior_state["value"].lower() != state["value"].lower():
                    risks.append(Risk(
                        id=f"R{risk_counter:03d}", severity="high", category="character_state",
                        title=f"{state['owner']} changes {state['kind']} state",
                        detail=(f"The {state['kind']} description changes between Scene {prior_scene.number} "
                                f"and Scene {scene.number} without an explicit transition."),
                        scene_numbers=[prior_scene.number, scene.number],
                        question=f"Is the change from '{prior_state['value']}' to '{state['value']}' intentional?",
                        evidence=[prior_state["evidence"], state["evidence"]],
                    ))
                    risk_counter += 1
            last_state[key] = (scene, state)

        for character in scene.characters:
            for (owner, kind), (prior_scene, prior_state) in list(last_state.items()):
                if owner == character and prior_scene.number < scene.number and (owner, kind) not in current_keys:
                    gap = scene.number - prior_scene.number
                    if gap <= 3 and kind in {"injury", "condition", "wearing"}:
                        risks.append(Risk(
                            id=f"R{risk_counter:03d}", severity="medium", category="continuity",
                            title=f"Confirm {character}'s {kind} continuity",
                            detail=f"A {kind} state is established in Scene {prior_scene.number}, but is not referenced when the character returns.",
                            scene_numbers=[prior_scene.number, scene.number],
                            question=f"Should '{prior_state['value']}' still be visible in Scene {scene.number}?",
                            evidence=[prior_state["evidence"], scene.heading],
                        ))
                        risk_counter += 1
                    # Wardrobe and visible physical states persist until the script explicitly
                    # changes or resolves them, so keep them in the continuity ledger.
                    if kind not in {"wearing", "injury", "condition"}:
                        last_state.pop((owner, kind), None)

    # Prop disappearance: important props mentioned once and never again, surfaced as low-risk questions.
    prop_scenes: dict[str, list[int]] = defaultdict(list)
    for scene in scenes:
        for prop in scene.props:
            prop_scenes[prop].append(scene.number)
    for prop, nums in sorted(prop_scenes.items()):
        if len(nums) == 1 and len(scenes) >= 3:
            scene = scenes[nums[0] - 1]
            risks.append(Risk(
                id=f"R{risk_counter:03d}", severity="low", category="prop",
                title=f"Single-scene prop: {prop}",
                detail=f"The {prop} appears only in Scene {scene.number}. Confirm whether it needs setup, reset, or later continuity.",
                scene_numbers=[scene.number],
                question=f"Is the {prop} intentionally limited to this scene?",
                evidence=[sentence for sentence in re.split(r"\n+|(?<=[.!?])\s+", scene.body) if re.search(rf"\b{re.escape(prop)}\b", sentence, re.I)][:2],
            ))
            risk_counter += 1

    # Consecutive scenes at same location with opposing day/night values.
    for previous, current in zip(scenes, scenes[1:]):
        if previous.location == current.location and {previous.time_of_day, current.time_of_day} == {"Day", "Night"}:
            risks.append(Risk(
                id=f"R{risk_counter:03d}", severity="medium", category="timeline",
                title="Time jump at the same location",
                detail=f"The story moves from {previous.time_of_day} to {current.time_of_day} at {current.location}.",
                scene_numbers=[previous.number, current.number],
                question="Is the time jump intentional, and is a transition needed in the script?",
                evidence=[previous.heading, current.heading],
            ))
            risk_counter += 1

    return _deduplicate_risks(risks)


def _deduplicate_risks(risks: Iterable[Risk]) -> list[Risk]:
    seen = set()
    output = []
    for risk in risks:
        key = (risk.category, risk.title, tuple(risk.scene_numbers))
        if key not in seen:
            seen.add(key)
            output.append(risk)
    return output


def risk_fingerprint(risk: dict) -> str:
    material = "|".join([
        risk.get("category", ""),
        risk.get("title", ""),
        ",".join(map(str, risk.get("scene_numbers", []))),
        "|".join(risk.get("evidence", [])),
    ])
    return hashlib.sha256(material.encode("utf-8")).hexdigest()[:20]


def analyze_screenplay(text: str, filename: str = "screenplay.txt") -> dict:
    scenes = parse_scenes(text)
    risks = detect_risks(scenes)
    character_counts = Counter(character for scene in scenes for character in scene.characters)
    prop_counts = Counter(prop for scene in scenes for prop in scene.props)
    locations = Counter(scene.location for scene in scenes)
    severity_counts = Counter(risk.severity for risk in risks)
    complexity_counts = Counter(scene.breakdown.get("complexity", "Low") for scene in scenes)
    risk_dicts = [asdict(risk) for risk in risks]
    for risk in risk_dicts:
        risk["fingerprint"] = risk_fingerprint(risk)
    return {
        "project": {"filename": filename, "title": filename.rsplit(".", 1)[0].replace("_", " ").title()},
        "summary": {
            "scene_count": len(scenes),
            "character_count": len(character_counts),
            "location_count": len(locations),
            "prop_count": len(prop_counts),
            "risk_count": len(risks),
            "high_risk_count": severity_counts["high"],
            "high_complexity_scene_count": complexity_counts["High"],
        },
        "scenes": [asdict(scene) for scene in scenes],
        "risks": risk_dicts,
        "characters": [{"name": name, "scene_count": count} for name, count in character_counts.most_common()],
        "props": [{"name": name, "scene_count": count} for name, count in prop_counts.most_common()],
        "locations": [{"name": name, "scene_count": count} for name, count in locations.most_common()],
    }


def build_markdown_report(analysis: dict, resolutions: dict | None = None) -> str:
    resolutions = resolutions or {}
    title = analysis["project"]["title"]
    summary = analysis["summary"]
    lines = [
        f"# ScriptGuard Production Analysis: {title}", "",
        "## Production Overview", "",
        f"- Scenes: {summary['scene_count']}",
        f"- Characters: {summary['character_count']}",
        f"- Locations: {summary['location_count']}",
        f"- Tracked props: {summary['prop_count']}",
        f"- Continuity risks: {summary['risk_count']}", "",
        "## Continuity Risks", "",
    ]
    if not analysis["risks"]:
        lines.append("No continuity risks were detected by the current rule set.")
    for risk in analysis["risks"]:
        status = resolutions.get(risk["id"], "Open")
        lines.extend([
            f"### {risk['id']} — {risk['title']}", "",
            f"- Severity: {risk['severity'].title()}",
            f"- Category: {risk['category'].replace('_', ' ').title()}",
            f"- Scenes: {', '.join(map(str, risk['scene_numbers']))}",
            f"- Status: {status}",
            f"- Finding: {risk['detail']}",
            f"- Production question: {risk['question']}", "",
        ])
    lines.extend(["## Scene Checklist", ""])
    for scene in analysis["scenes"]:
        breakdown = scene.get("breakdown", {})
        elements = breakdown.get("elements", {})
        lines.extend([
            f"### Scene {scene['number']}: {scene['heading']}", "",
            f"- Characters: {', '.join(scene['characters']) or 'None identified'}",
            f"- Props: {', '.join(scene['props']) or 'None identified'}",
            f"- Complexity: {breakdown.get('complexity', 'Low')}",
            f"- Departments: {', '.join(breakdown.get('departments', [])) or 'General production'}",
            f"- Production flags: {', '.join(breakdown.get('flags', [])) or 'None identified'}",
            f"- Wardrobe: {', '.join(elements.get('wardrobe', [])) or 'None identified'}",
            f"- Vehicles: {', '.join(elements.get('vehicles', [])) or 'None identified'}",
            f"- SFX / Stunts: {', '.join(elements.get('sfx', []) + elements.get('stunts', [])) or 'None identified'}",
            "- [ ] Confirm wardrobe and appearance",
            "- [ ] Confirm hero props and reset requirements",
            "- [ ] Confirm time-of-day and lighting continuity",
            "- [ ] Record continuity photos after the take", "",
        ])
    lines.extend(["---", "Generated by ScriptGuard. Automated findings require human review."])
    return "\n".join(lines)
