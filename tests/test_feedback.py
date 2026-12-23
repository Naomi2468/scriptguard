import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import server
from core import analyze_screenplay


SCRIPT = """INT. ROOM - DAY

MAYA
Hello.

Maya holds a phone.

INT. HALL

MAYA
Wait.
"""


class FeedbackTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.original_db = server.DB_PATH
        server.DB_PATH = Path(self.temp.name) / "test.db"

    def tearDown(self):
        server.DB_PATH = self.original_db
        self.temp.cleanup()

    def test_review_persists_and_enriches_risk(self):
        analysis = analyze_screenplay(SCRIPT, "test.fountain")
        risk = analysis["risks"][0]
        server.save_review({
            "project_id": "project-1",
            "fingerprint": risk["fingerprint"],
            "risk_id": risk["id"],
            "category": risk["category"],
            "decision": "Confirmed",
            "reason_code": "confirmed_issue",
            "note": "Add DAY or NIGHT.",
            "apply_similar": False,
        })
        enriched = server.enrich_with_feedback(analysis, "project-1")
        self.assertEqual(enriched["risks"][0]["review"]["decision"], "Confirmed")
        self.assertEqual(enriched["feedback_summary"]["reviewed"], 1)

    def test_project_preference_applies_to_similar_category(self):
        analysis = analyze_screenplay(SCRIPT, "test.fountain")
        risk = analysis["risks"][0]
        server.save_review({
            "project_id": "project-2",
            "fingerprint": "different-finding",
            "risk_id": "OLD",
            "category": risk["category"],
            "decision": "Intentional",
            "reason_code": "creative_choice",
            "note": "Time is intentionally unspecified.",
            "apply_similar": True,
        })
        enriched = server.enrich_with_feedback(analysis, "project-2")
        self.assertEqual(enriched["risks"][0]["review"]["source"], "project_preference")
        self.assertEqual(enriched["feedback_summary"]["learned_preferences"], 1)

    def test_preference_can_be_paused_reenabled_and_deleted(self):
        analysis = analyze_screenplay(SCRIPT, "test.fountain")
        risk = analysis["risks"][0]
        server.save_review({
            "project_id": "project-3", "fingerprint": "old-finding", "risk_id": "OLD",
            "category": risk["category"], "decision": "Dismissed",
            "reason_code": "background_element", "note": "Not required", "apply_similar": True,
        })
        server.manage_preference({"project_id": "project-3", "category": risk["category"], "action": "disable"})
        paused = server.enrich_with_feedback(analysis, "project-3")
        self.assertEqual(paused["risks"][0]["review"]["decision"], "Open")
        self.assertEqual(paused["learned_preferences"][0]["active"], 0)
        server.manage_preference({"project_id": "project-3", "category": risk["category"], "action": "enable"})
        enabled = server.enrich_with_feedback(analysis, "project-3")
        self.assertEqual(enabled["risks"][0]["review"]["decision"], "Dismissed")
        server.manage_preference({"project_id": "project-3", "category": risk["category"], "action": "delete"})
        deleted = server.enrich_with_feedback(analysis, "project-3")
        self.assertEqual(deleted["learned_preferences"], [])

    def test_breakdown_human_edit_persists(self):
        analysis = analyze_screenplay(SCRIPT, "test.fountain")
        edit = analysis["scenes"][0]["breakdown"]
        edit["elements"]["props"] = ["hero phone", "keys"]
        edit["departments"] = ["Props", "Cast"]
        edit["flags"] = ["Hero prop reset"]
        edit["complexity"] = "High"
        server.save_breakdown_edit({"project_id": "project-4", "scene_number": 1, "breakdown": edit})
        enriched = server.enrich_with_breakdown_edits(analyze_screenplay(SCRIPT), "project-4")
        scene = enriched["scenes"][0]
        self.assertEqual(scene["breakdown"]["source"], "human_edit")
        self.assertEqual(scene["breakdown"]["complexity"], "High")
        self.assertIn("hero phone", scene["breakdown"]["elements"]["props"])

    def test_local_account_password_and_project_repository(self):
        user = server.create_user("Naomi", "naomi@example.com", "secure-pass-123")
        logged_in, token = server.login_user("naomi@example.com", "secure-pass-123")
        self.assertEqual(logged_in["id"], user["id"])
        self.assertTrue(token)
        analysis = analyze_screenplay(SCRIPT, "saved.fountain")
        server.save_project(user["id"], "saved-project", "saved.fountain", SCRIPT.encode(), analysis)
        with server.db() as connection:
            project = connection.execute("SELECT * FROM projects WHERE id=? AND user_id=?", ("saved-project", user["id"])).fetchone()
            password = connection.execute("SELECT password_hash FROM users WHERE id=?", (user["id"],)).fetchone()[0]
        self.assertIsNotNone(project)
        self.assertNotIn("secure-pass-123", password)

    def test_demo_sessions_are_isolated(self):
        first_user, first_token = server.create_demo_session()
        second_user, second_token = server.create_demo_session()
        self.assertNotEqual(first_user["id"], second_user["id"])
        self.assertNotEqual(first_user["email"], second_user["email"])
        self.assertNotEqual(first_token, second_token)
        self.assertEqual(first_user["name"], "Demo Visitor")


if __name__ == "__main__":
    unittest.main()
