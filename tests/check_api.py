"""Приёмочная проверка на чистой базе через настоящий HTTP-сервер."""
import hashlib
import http.client
import json
import os
from pathlib import Path
import secrets
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    PORT = sock.getsockname()[1]


def call(method, path, status, data=None, headers=None):
    connection = http.client.HTTPConnection("127.0.0.1", PORT, timeout=5)
    try:
        connection.request(method, "/api" + path, json.dumps(data) if data is not None else None,
                           {"Content-Type": "application/json", **(headers or {})})
        response = connection.getresponse()
        body = response.read()
        assert response.status == status, (method, path, response.status, status)
        if status == 204:
            assert not body
        if status == 401:
            assert response.getheader("WWW-Authenticate") == "Bearer"
        return json.loads(body) if body else None, response.headers
    finally:
        connection.close()


@contextmanager
def server(folder):
    process = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app",
                                "--port", str(PORT), "--log-level", "warning", "--no-access-log"],
                               cwd=folder, env={**os.environ, "PYTHONPATH": str(ROOT)})
    try:
        for _ in range(100):
            if process.poll() is not None:
                raise RuntimeError("Сервер завершился при запуске")
            try:
                assert call("GET", "/health", 200)[0] == {"status": "ok"}
                break
            except OSError:
                time.sleep(0.1)
        else:
            raise RuntimeError("Сервер не ответил")
        yield
    finally:
        process.terminate()
        process.wait(timeout=10)


def bearer(token):
    return {"Authorization": "Bearer " + token}


def cookie(token):
    return {"Cookie": "access_token=" + token}


def check(folder):
    alice = {"username": "student_a", "password": " " + secrets.token_hex(12) + " "}
    bob = {"username": "student_b", "password": secrets.token_hex(12)}
    with server(folder):
        profile = call("POST", "/users/register", 201, alice)[0]
        assert set(profile) == {"id", "username", "created_at"} and profile["created_at"].endswith("Z")
        assert call("POST", "/users/register", 201, bob)[0]["id"] != profile["id"]
        call("POST", "/users/register", 409, alice)
        bad = call("POST", "/auth/login", 401, {**alice, "password": alice["password"].strip()})[0]
        assert call("POST", "/auth/login", 401, {**alice, "username": "unknown"})[0] == bad
        response, headers = call("POST", "/auth/login", 200, alice)
        token = response["access_token"]
        assert response["expires_in"] == 86400 and response["token_type"] == "bearer"
        assert all(part in headers["Set-Cookie"].lower() for part in
                   ("httponly", "samesite=lax", "max-age=86400", "path=/"))
        assert "access_token=" + token in headers["Set-Cookie"]
        auth = bearer(token)
        assert call("GET", "/users/me", 200, headers=auth)[0] == profile
        assert call("GET", "/users/me", 200, headers=cookie(token))[0] == profile
        for invalid in ({}, bearer("invalid"), {**cookie(token), **bearer("invalid")},
                        {**cookie(token), "Authorization": "Basic wrong"}):
            call("GET", "/users/me", 401, headers=invalid)
        call("PATCH", "/users/me", 409, {"username": bob["username"]}, auth)
        alice["username"] = "student_new"
        for _ in range(2):
            assert call("PATCH", "/users/me", 200, {"username": alice["username"]}, auth)[0]["id"] == profile["id"]
        second = call("POST", "/auth/login", 200, alice)[0]["access_token"]
        other = bearer(call("POST", "/auth/login", 200, bob)[0]["access_token"])
        task = call("POST", "/tasks", 201, {"title": "  Отчёт  "}, auth)[0]
        path = "/tasks/" + str(task["id"])
        assert task["title"] == "Отчёт" and task["user_id"] == profile["id"]
        assert (task["status"], task["priority"]) == ("pending", "medium")
        assert task["created_at"] == task["updated_at"] and task["created_at"].endswith("Z")
        fields = {"status": "completed", "priority": "high", "due_date": "2020-03-01", "description": "Черновик"}
        changed = call("PATCH", path, 200, fields, auth)[0]
        assert all(changed[k] == v for k, v in fields.items()) and changed["updated_at"] > task["updated_at"]
        changed = call("PATCH", path, 200, {"due_date": None, "description": None, "status": "in_progress"}, auth)[0]
        assert changed["due_date"] is None and changed["description"] is None
        assert changed["title"] == task["title"] and changed["created_at"] == task["created_at"]
        for method, data in [("GET", None), ("PATCH", {"title": "Чужая"}), ("DELETE", None)]:
            assert call(method, path, 404, data, other)[0] == call(method, "/tasks/9999", 404, data, other)[0]
        for data in ({}, {"title": "   "}, {"status": None}, {"priority": "other"}, {"due_date": "вчера"},
                     {"user_id": 2}, {"updated_at": "2020-01-01"}, {"other": 1}):
            call("PATCH", path, 422, data, auth)
        assert call("GET", path, 200, headers=auth)[0] == changed
        call("POST", "/tasks", 422, {"title": "Чужая", "user_id": 2}, auth)
        new = {"title": "Отчёт 2", "priority": "high", "status": "in_progress", "due_date": "2026-12-02"}
        newest = call("POST", "/tasks", 201, new, auth)[0]
        call("POST", "/tasks", 201, new, other)
        call("POST", "/tasks", 201, {"title": "Лекция"}, auth)
        query = "/tasks?" + urlencode({"search": " Отчёт ", "priority": "high", "status": "in_progress", "limit": 1})
        for offset, expected in enumerate(([newest], [changed], [])):
            page = call("GET", query + "&offset=" + str(offset), 200, headers=auth)[0]
            assert page == {"total": 2, "items": expected, "limit": 1, "offset": offset}
        dated_page = call("GET", query + "&due_date=2026-12-02", 200, headers=auth)[0]
        assert dated_page == {"total": 1, "items": [newest], "limit": 1, "offset": 0}
        assert call("GET", "/tasks?due_date=2026-12-03", 200, headers=auth)[0]["total"] == 0
        for suffix in ("?search=%20", "?limit=101", "?offset=-1", "?priority=wrong", "?due_date=invalid", "/0"):
            call("GET", "/tasks" + suffix, 422, headers=auth)
    with sqlite3.connect(Path(folder) / "taskbox.db") as db:
        assert db.execute("SELECT password_hash FROM users WHERE id=?", (profile["id"],)).fetchone()[0].startswith("$argon2")
        hashed = hashlib.sha256(second.encode()).hexdigest()
        assert db.execute("SELECT count(*) FROM auth_sessions WHERE token_hash=?", (hashed,)).fetchone() == (1,)
        db.execute("UPDATE auth_sessions SET expires_at='2000-01-01' WHERE token_hash=?", (hashed,))
    db.close()
    with server(folder):
        assert call("GET", path, 200, headers=auth)[0] == changed
        call("GET", "/users/me", 401, headers=bearer(second))
        still_valid = bearer(call("POST", "/auth/login", 200, alice)[0]["access_token"])
        call("DELETE", path, 204, headers=auth)
        call("DELETE", path, 404, headers=auth)
        assert "Max-Age=0" in call("POST", "/auth/logout", 204, headers=auth)[1]["Set-Cookie"]
        for revoked in (auth, cookie(token)):
            call("GET", "/users/me", 401, headers=revoked)
        call("GET", "/users/me", 200, headers=still_valid)
        for url in ("/docs", "/openapi.json"):
            conn = http.client.HTTPConnection("127.0.0.1", PORT)
            conn.request("GET", url)
            result = conn.getresponse()
            assert result.status == 200
            if url.endswith("json"):
                spec = json.load(result)
                assert len(spec["paths"]) == 7
                assert len(spec["paths"]["/api/users/me"]["get"]["security"]) == 2
            conn.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        check(folder)
    print("OK")
