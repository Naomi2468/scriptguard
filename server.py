from __future__ import annotations

import base64
import json
import mimetypes
import hashlib
import hmac
import os
import secrets
import sys
import sqlite3
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from http.cookies import SimpleCookie
from urllib.parse import parse_qs, urlparse

from core import analyze_screenplay, build_markdown_report
from agent import agent_status, run_agent


ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
DB_PATH = Path(os.environ.get("SCRIPTGUARD_DB_PATH", ROOT / "scriptguard.db"))


def db() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.executescript("""
        CREATE TABLE IF NOT EXISTS reviews (
            project_id TEXT NOT NULL,
            fingerprint TEXT NOT NULL,
            risk_id TEXT NOT NULL,
            category TEXT NOT NULL,
            decision TEXT NOT NULL,
            reason_code TEXT NOT NULL DEFAULT '',
            note TEXT NOT NULL DEFAULT '',
            apply_similar INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (project_id, fingerprint)
        );
        CREATE TABLE IF NOT EXISTS preferences (
            project_id TEXT NOT NULL,
            category TEXT NOT NULL,
            decision TEXT NOT NULL,
            reason_code TEXT NOT NULL DEFAULT '',
            note TEXT NOT NULL DEFAULT '',
            active INTEGER NOT NULL DEFAULT 1,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (project_id, category)
        );
        CREATE TABLE IF NOT EXISTS breakdown_edits (
            project_id TEXT NOT NULL,
            scene_number INTEGER NOT NULL,
            breakdown_json TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (project_id, scene_number)
        );
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS sessions (
            token TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS projects (
            id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            filename TEXT NOT NULL,
            title TEXT NOT NULL,
            raw_data TEXT NOT NULL,
            scene_count INTEGER NOT NULL,
            risk_count INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS activity_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            project_id TEXT NOT NULL,
            action TEXT NOT NULL,
            detail TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS agent_runs (
            project_id TEXT PRIMARY KEY,
            result_json TEXT NOT NULL,
            model TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
    """)
    return connection


def password_hash(password: str, salt: bytes | None = None) -> str:
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters")
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000)
    return f"{salt.hex()}:{digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt_hex, expected = stored.split(":", 1)
    actual = password_hash(password, bytes.fromhex(salt_hex)).split(":", 1)[1]
    return hmac.compare_digest(actual, expected)


def create_user(name: str, email: str, password: str) -> dict:
    name, email = name.strip(), email.strip().lower()
    if not name or "@" not in email:
        raise ValueError("Enter a valid name and email")
    now = datetime.now(timezone.utc).isoformat()
    try:
        with db() as connection:
            cursor = connection.execute("INSERT INTO users(email,name,password_hash,created_at) VALUES(?,?,?,?)", (email, name, password_hash(password), now))
            return {"id": cursor.lastrowid, "name": name, "email": email}
    except sqlite3.IntegrityError as exc:
        raise ValueError("An account with that email already exists") from exc


def login_user(email: str, password: str) -> tuple[dict, str]:
    with db() as connection:
        row = connection.execute("SELECT * FROM users WHERE email = ?", (email.strip().lower(),)).fetchone()
        if not row or not verify_password(password, row["password_hash"]):
            raise ValueError("Incorrect email or password")
        token = secrets.token_urlsafe(32)
        connection.execute("INSERT INTO sessions(token,user_id,created_at) VALUES(?,?,?)", (token, row["id"], datetime.now(timezone.utc).isoformat()))
    return {"id": row["id"], "name": row["name"], "email": row["email"]}, token


def create_demo_session() -> tuple[dict, str]:
    """Create an isolated, disposable workspace for a portfolio visitor."""
    suffix = secrets.token_hex(8)
    user = create_user("Demo Visitor", f"demo-{suffix}@scriptguard.local", secrets.token_urlsafe(24))
    token = secrets.token_urlsafe(32)
    with db() as connection:
        connection.execute(
            "INSERT INTO sessions(token,user_id,created_at) VALUES(?,?,?)",
            (token, user["id"], datetime.now(timezone.utc).isoformat()),
        )
    return user, token


def save_project(user_id: int, project_id: str, filename: str, raw: bytes, analysis: dict) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with db() as connection:
        connection.execute("""INSERT INTO projects(id,user_id,filename,title,raw_data,scene_count,risk_count,created_at,updated_at)
            VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET raw_data=excluded.raw_data,scene_count=excluded.scene_count,risk_count=excluded.risk_count,updated_at=excluded.updated_at""",
            (project_id,user_id,filename,analysis["project"]["title"],base64.b64encode(raw).decode(),analysis["summary"]["scene_count"],analysis["summary"]["risk_count"],now,now))


def log_activity(user_id: int, project_id: str, action: str, detail: str) -> None:
    with db() as connection:
        connection.execute("INSERT INTO activity_log(user_id,project_id,action,detail,created_at) VALUES(?,?,?,?,?)", (user_id, project_id, action, detail, datetime.now(timezone.utc).isoformat()))


def attach_agent_run(analysis: dict, project_id: str) -> dict:
    with db() as connection:
        row = connection.execute("SELECT result_json FROM agent_runs WHERE project_id=?", (project_id,)).fetchone()
    analysis["agent_run"] = json.loads(row["result_json"]) if row else None
    analysis["agent_status"] = agent_status()
    return analysis


def load_feedback(project_id: str) -> tuple[dict, dict]:
    with db() as connection:
        reviews = {row["fingerprint"]: dict(row) for row in connection.execute(
            "SELECT * FROM reviews WHERE project_id = ?", (project_id,)
        )}
        preferences = {row["category"]: dict(row) for row in connection.execute(
            "SELECT * FROM preferences WHERE project_id = ? AND active = 1", (project_id,)
        )}
    return reviews, preferences


def list_preferences(project_id: str) -> list[dict]:
    with db() as connection:
        return [dict(row) for row in connection.execute(
            "SELECT * FROM preferences WHERE project_id = ? ORDER BY active DESC, updated_at DESC",
            (project_id,),
        )]


def enrich_with_breakdown_edits(analysis: dict, project_id: str) -> dict:
    with db() as connection:
        edits = {row["scene_number"]: dict(row) for row in connection.execute(
            "SELECT * FROM breakdown_edits WHERE project_id = ?", (project_id,)
        )}
    for scene in analysis.get("scenes", []):
        edit = edits.get(scene["number"])
        if edit:
            scene["breakdown"] = json.loads(edit["breakdown_json"])
            scene["breakdown"]["source"] = "human_edit"
            scene["breakdown"]["updated_at"] = edit["updated_at"]
        else:
            scene.setdefault("breakdown", {})["source"] = "agent"
    analysis.setdefault("summary", {})["edited_breakdown_scene_count"] = len(edits)
    return analysis


def save_breakdown_edit(payload: dict) -> None:
    project_id, scene_number, breakdown = payload.get("project_id"), payload.get("scene_number"), payload.get("breakdown")
    if not project_id or not scene_number or not isinstance(breakdown, dict):
        raise ValueError("Project, scene number, and breakdown are required")
    if breakdown.get("complexity") not in {"Low", "Medium", "High"}:
        raise ValueError("Unknown complexity level")
    clean = {
        "elements": {key: sorted(set(map(str, breakdown.get("elements", {}).get(key, [])))) for key in ["cast", "props", "wardrobe", "vehicles", "sfx", "stunts", "animals", "extras"]},
        "departments": sorted(set(map(str, breakdown.get("departments", [])))),
        "flags": sorted(set(map(str, breakdown.get("flags", [])))),
        "complexity": breakdown["complexity"],
    }
    now = datetime.now(timezone.utc).isoformat()
    with db() as connection:
        connection.execute("""
            INSERT INTO breakdown_edits(project_id, scene_number, breakdown_json, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(project_id, scene_number) DO UPDATE SET breakdown_json=excluded.breakdown_json, updated_at=excluded.updated_at
        """, (project_id, int(scene_number), json.dumps(clean), now))


def enrich_with_feedback(analysis: dict, project_id: str) -> dict:
    reviews, preferences = load_feedback(project_id)
    for risk in analysis["risks"]:
        exact = reviews.get(risk["fingerprint"])
        learned = preferences.get(risk["category"])
        if exact:
            risk["review"] = {
                "decision": exact["decision"], "reason_code": exact["reason_code"],
                "note": exact["note"], "apply_similar": bool(exact["apply_similar"]),
                "source": "human_review",
            }
        elif learned:
            risk["review"] = {
                "decision": learned["decision"], "reason_code": learned["reason_code"],
                "note": learned["note"], "apply_similar": True,
                "source": "project_preference",
            }
        else:
            risk["review"] = {"decision": "Open", "reason_code": "", "note": "", "apply_similar": False, "source": "none"}
    reviewed = [r for r in analysis["risks"] if r["review"]["decision"] != "Open"]
    analysis["feedback_summary"] = {
        "reviewed": len(reviewed),
        "confirmed": sum(r["review"]["decision"] == "Confirmed" for r in reviewed),
        "intentional": sum(r["review"]["decision"] == "Intentional" for r in reviewed),
        "resolved": sum(r["review"]["decision"] == "Resolved" for r in reviewed),
        "dismissed": sum(r["review"]["decision"] == "Dismissed" for r in reviewed),
        "open": len(analysis["risks"]) - len(reviewed),
        "learned_preferences": len(preferences),
    }
    analysis["project"]["id"] = project_id
    analysis["learned_preferences"] = list_preferences(project_id)
    return analysis


def save_review(payload: dict) -> None:
    required = ["project_id", "fingerprint", "risk_id", "category", "decision"]
    missing = [key for key in required if not payload.get(key)]
    if missing:
        raise ValueError("Missing review fields: " + ", ".join(missing))
    if payload["decision"] not in {"Open", "Confirmed", "Intentional", "Resolved", "Dismissed"}:
        raise ValueError("Unknown review decision")
    now = datetime.now(timezone.utc).isoformat()
    apply_similar = int(bool(payload.get("apply_similar")))
    with db() as connection:
        connection.execute("""
            INSERT INTO reviews(project_id, fingerprint, risk_id, category, decision, reason_code, note, apply_similar, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(project_id, fingerprint) DO UPDATE SET
              risk_id=excluded.risk_id, category=excluded.category, decision=excluded.decision,
              reason_code=excluded.reason_code, note=excluded.note,
              apply_similar=excluded.apply_similar, updated_at=excluded.updated_at
        """, (payload["project_id"], payload["fingerprint"], payload["risk_id"], payload["category"],
              payload["decision"], payload.get("reason_code", ""), payload.get("note", ""), apply_similar, now))
        if apply_similar and payload["decision"] != "Open":
            connection.execute("""
                INSERT INTO preferences(project_id, category, decision, reason_code, note, active, updated_at)
                VALUES (?, ?, ?, ?, ?, 1, ?)
                ON CONFLICT(project_id, category) DO UPDATE SET
                  decision=excluded.decision, reason_code=excluded.reason_code,
                  note=excluded.note, active=1, updated_at=excluded.updated_at
            """, (payload["project_id"], payload["category"], payload["decision"],
                  payload.get("reason_code", ""), payload.get("note", ""), now))


def manage_preference(payload: dict) -> None:
    project_id = payload.get("project_id")
    category = payload.get("category")
    action = payload.get("action")
    if not project_id or not category:
        raise ValueError("Project and category are required")
    with db() as connection:
        if action == "delete":
            connection.execute(
                "DELETE FROM preferences WHERE project_id = ? AND category = ?",
                (project_id, category),
            )
        elif action in {"enable", "disable"}:
            result = connection.execute(
                "UPDATE preferences SET active = ?, updated_at = ? WHERE project_id = ? AND category = ?",
                (int(action == "enable"), datetime.now(timezone.utc).isoformat(), project_id, category),
            )
            if result.rowcount == 0:
                raise ValueError("Preference rule not found")
        else:
            raise ValueError("Unknown preference action")


def extract_text(filename: str, content: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix in {".txt", ".fountain", ".md"}:
        return content.decode("utf-8", errors="replace")
    if suffix == ".pdf":
        from pypdf import PdfReader

        return "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(content)).pages)
    if suffix == ".docx":
        from docx import Document

        return "\n".join(paragraph.text for paragraph in Document(BytesIO(content)).paragraphs)
    raise ValueError("Supported files: TXT, Fountain, Markdown, PDF, and DOCX")


class Handler(SimpleHTTPRequestHandler):
    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store, max-age=0")
        super().end_headers()

    def translate_path(self, path: str) -> str:
        clean = path.split("?", 1)[0].split("#", 1)[0]
        if clean == "/":
            clean = "/index.html"
        return str(STATIC / clean.lstrip("/"))

    def _json(self, status: int, data: dict, cookie: str | None = None) -> None:
        payload = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(payload)

    def _user(self) -> dict | None:
        cookies = SimpleCookie(self.headers.get("Cookie", ""))
        token = cookies.get("sg_session")
        if not token:
            return None
        with db() as connection:
            row = connection.execute("SELECT users.id,users.name,users.email FROM sessions JOIN users ON users.id=sessions.user_id WHERE sessions.token=?", (token.value,)).fetchone()
        return dict(row) if row else None

    def _require_user(self) -> dict:
        user = self._user()
        if not user:
            raise PermissionError("Please sign in")
        return user

    def _owns_project(self, user_id: int, project_id: str) -> None:
        with db() as connection:
            row = connection.execute("SELECT 1 FROM projects WHERE id=? AND user_id=?", (project_id, user_id)).fetchone()
        if not row:
            raise PermissionError("Project not found")

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if not parsed.path.startswith("/api/"):
            return super().do_GET()
        try:
            if parsed.path == "/api/session":
                user = self._user()
                self._json(200 if user else 401, {"user": user} if user else {"error": "Not signed in"})
                return
            user = self._require_user()
            if parsed.path == "/api/projects":
                with db() as connection:
                    rows = [dict(r) for r in connection.execute("SELECT id,title,filename,scene_count,risk_count,created_at,updated_at FROM projects WHERE user_id=? ORDER BY updated_at DESC", (user["id"],))]
                self._json(200, {"projects": rows})
                return
            if parsed.path == "/api/agent/status":
                self._json(200, agent_status())
                return
            if parsed.path == "/api/history":
                project_id = parse_qs(parsed.query).get("project_id", [""])[0]
                query = "SELECT action,detail,created_at,project_id FROM activity_log WHERE user_id=?"
                params: list = [user["id"]]
                if project_id:
                    query += " AND project_id=?"; params.append(project_id)
                query += " ORDER BY created_at DESC LIMIT 100"
                with db() as connection:
                    rows = [dict(r) for r in connection.execute(query, params)]
                self._json(200, {"history": rows})
                return
            self._json(404, {"error": "Not found"})
        except PermissionError as exc:
            self._json(401, {"error": str(exc)})
        except Exception as exc:
            self._json(400, {"error": str(exc)})

    def do_POST(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length) or b"{}")
            if self.path == "/api/register":
                user = create_user(body.get("name", ""), body.get("email", ""), body.get("password", ""))
                user, token = login_user(user["email"], body["password"])
                self._json(200, {"user": user}, f"sg_session={token}; HttpOnly; SameSite=Strict; Path=/")
                return
            if self.path == "/api/login":
                user, token = login_user(body.get("email", ""), body.get("password", ""))
                self._json(200, {"user": user}, f"sg_session={token}; HttpOnly; SameSite=Strict; Path=/")
                return
            if self.path == "/api/demo":
                user, token = create_demo_session()
                self._json(200, {"user": user, "demo": True}, f"sg_session={token}; HttpOnly; SameSite=Strict; Path=/")
                return
            if self.path == "/api/logout":
                cookies = SimpleCookie(self.headers.get("Cookie", "")); token = cookies.get("sg_session")
                if token:
                    with db() as connection: connection.execute("DELETE FROM sessions WHERE token=?", (token.value,))
                self._json(200, {"signed_out": True}, "sg_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0")
                return
            user = self._require_user()
            if self.path == "/api/analyze":
                filename = body.get("filename", "screenplay.txt")
                raw = base64.b64decode(body.get("data", ""), validate=True)
                if len(raw) > 12 * 1024 * 1024:
                    raise ValueError("File is larger than the 12 MB MVP limit")
                text = extract_text(filename, raw)
                if not text.strip():
                    raise ValueError("No readable screenplay text was found")
                project_id = hashlib.sha256((str(user["id"]) + "\n" + filename + "\n" + text).encode("utf-8")).hexdigest()[:20]
                analysis = enrich_with_breakdown_edits(analyze_screenplay(text, filename), project_id)
                analysis = enrich_with_feedback(analysis, project_id)
                save_project(user["id"], project_id, filename, raw, analysis)
                log_activity(user["id"], project_id, "script_saved", f"Saved and analyzed {filename}")
                self._json(200, attach_agent_run(analysis, project_id))
                return
            if self.path == "/api/project/load":
                self._owns_project(user["id"], body.get("project_id", ""))
                with db() as connection:
                    project = connection.execute("SELECT * FROM projects WHERE id=?", (body["project_id"],)).fetchone()
                    connection.execute("UPDATE projects SET updated_at=? WHERE id=?", (datetime.now(timezone.utc).isoformat(), body["project_id"]))
                raw = base64.b64decode(project["raw_data"]); text = extract_text(project["filename"], raw)
                analysis = enrich_with_breakdown_edits(analyze_screenplay(text, project["filename"]), project["id"])
                self._json(200, attach_agent_run(enrich_with_feedback(analysis, project["id"]), project["id"]))
                return
            if self.path == "/api/agent/run":
                project_id = body.get("project_id", "")
                self._owns_project(user["id"], project_id)
                if not agent_status()["enabled"]:
                    raise ValueError("OPENAI_API_KEY is not configured")
                with db() as connection:
                    project = connection.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
                raw = base64.b64decode(project["raw_data"]); text = extract_text(project["filename"], raw)
                baseline = enrich_with_breakdown_edits(analyze_screenplay(text, project["filename"]), project_id)
                baseline = enrich_with_feedback(baseline, project_id)
                result = run_agent(text, baseline)
                now = datetime.now(timezone.utc).isoformat()
                with db() as connection:
                    connection.execute("INSERT INTO agent_runs(project_id,result_json,model,created_at) VALUES(?,?,?,?) ON CONFLICT(project_id) DO UPDATE SET result_json=excluded.result_json,model=excluded.model,created_at=excluded.created_at", (project_id,json.dumps(result),result["model"],now))
                log_activity(user["id"], project_id, "ai_agent_run", f"Ran {result['model']} with {len(result['selected_skills'])} skills")
                baseline["agent_run"] = result; baseline["agent_status"] = agent_status()
                self._json(200, baseline)
                return
            if self.path == "/api/breakdown":
                self._owns_project(user["id"], body.get("project_id", ""))
                save_breakdown_edit(body)
                log_activity(user["id"], body["project_id"], "breakdown_edited", f"Corrected Scene {body.get('scene_number')} production breakdown")
                analysis = body.get("analysis")
                if analysis:
                    analysis = enrich_with_breakdown_edits(analysis, body["project_id"])
                    self._json(200, enrich_with_feedback(analysis, body["project_id"]))
                else:
                    self._json(200, {"saved": True})
                return
            if self.path == "/api/review":
                self._owns_project(user["id"], body.get("project_id", ""))
                save_review(body)
                log_activity(user["id"], body["project_id"], "risk_reviewed", f"Marked {body.get('risk_id')} as {body.get('decision')}")
                analysis = body.get("analysis")
                if analysis:
                    self._json(200, enrich_with_feedback(analysis, body["project_id"]))
                else:
                    self._json(200, {"saved": True})
                return
            if self.path == "/api/preference":
                self._owns_project(user["id"], body.get("project_id", ""))
                manage_preference(body)
                log_activity(user["id"], body["project_id"], "rule_changed", f"{body.get('action','updated').title()} {body.get('category')} feedback rule")
                analysis = body.get("analysis")
                if analysis:
                    self._json(200, enrich_with_feedback(analysis, body["project_id"]))
                else:
                    self._json(200, {"saved": True})
                return
            if self.path == "/api/report":
                report = build_markdown_report(body.get("analysis", {}), body.get("resolutions", {}))
                self._json(200, {"report": report})
                return
            self._json(404, {"error": "Not found"})
        except PermissionError as exc:
            self._json(401, {"error": str(exc)})
        except Exception as exc:
            self._json(400, {"error": str(exc)})

    def log_message(self, fmt: str, *args) -> None:
        sys.stdout.write("[ScriptGuard] " + fmt % args + "\n")


def run(host: str = "127.0.0.1", port: int = 8765) -> None:
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"ScriptGuard is running at http://{host}:{port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping ScriptGuard.")
    finally:
        server.server_close()


if __name__ == "__main__":
    run(os.environ.get("HOST", "127.0.0.1"), int(os.environ.get("PORT", "8765")))
