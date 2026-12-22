import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import analyze_screenplay, build_markdown_report, parse_scenes
from agent import execute_skill, validate_grounding


SAMPLE = """INT. KITCHEN - DAY

MAYA
Hello.

Maya wears a blue jacket and holds a phone.

EXT. STREET - NIGHT

MAYA
I'm late.

Maya wears a red coat.

INT. OFFICE

JON
Sit down.
"""


class CoreTests(unittest.TestCase):
    def test_scene_parser(self):
        scenes = parse_scenes(SAMPLE)
        self.assertEqual(len(scenes), 3)
        self.assertEqual(scenes[0].location, "Kitchen")
        self.assertEqual(scenes[1].time_of_day, "Night")
        self.assertIn("Maya", scenes[0].characters)

    def test_risks_include_state_change_and_missing_time(self):
        result = analyze_screenplay(SAMPLE)
        categories = {risk["category"] for risk in result["risks"]}
        self.assertIn("character_state", categories)
        self.assertIn("scheduling", categories)

    def test_report_contains_human_review_status(self):
        result = analyze_screenplay(SAMPLE)
        first = result["risks"][0]["id"]
        report = build_markdown_report(result, {first: "Confirmed"})
        self.assertIn("ScriptGuard Production Analysis", report)
        self.assertIn("Status: Confirmed", report)

    def test_empty_script(self):
        result = analyze_screenplay("")
        self.assertEqual(result["summary"]["scene_count"], 0)

    def test_breakdown_extracts_departments_and_complexity(self):
        script = """EXT. CITY STREET - NIGHT

MAYA runs through a crowd in the rain. A taxi crash sends broken glass across the street.
"""
        result = analyze_screenplay(script)
        breakdown = result["scenes"][0]["breakdown"]
        self.assertIn("Transportation", breakdown["departments"])
        self.assertIn("Special Effects", breakdown["departments"])
        self.assertIn("Stunts", breakdown["departments"])
        self.assertIn("Night shoot", breakdown["flags"])
        self.assertEqual(breakdown["complexity"], "High")

    def test_agent_rejects_ungrounded_claims(self):
        result = validate_grounding({"summary": "Test", "findings": [
            {"title": "Grounded", "evidence_quote": "Maya wears a blue jacket"},
            {"title": "Invented", "evidence_quote": "A helicopter explodes"},
        ]}, SAMPLE)
        self.assertEqual(result["evaluation"]["grounded_findings"], 1)
        self.assertEqual(result["evaluation"]["rejected_ungrounded"], 1)
        self.assertEqual(result["evaluation"]["evidence_coverage"], 0.5)

    def test_agent_skill_executes_local_analysis(self):
        analysis = analyze_screenplay(SAMPLE)
        result = execute_skill("inspect_continuity_risks", {"severity": "high_medium"}, analysis)
        self.assertTrue(result["risks"])
        self.assertTrue(all(risk["severity"] in {"high", "medium"} for risk in result["risks"]))


if __name__ == "__main__":
    unittest.main()
