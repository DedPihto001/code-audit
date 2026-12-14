"""HTTP routes for the audited user service."""

import json
import threading
from concurrent.futures import ThreadPoolExecutor

from flask import Blueprint, current_app, jsonify, request

from .db import get_db

api = Blueprint("api", __name__)
_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="slow-task")


class ActiveUserRegistry:
    """A bounded, thread-safe registry with idempotent additions."""

    def __init__(self, max_size: int = 50) -> None:
        self._max_size = max_size
        self._users: list[int] = []
        self._lock = threading.Lock()

    def add(self, user_id: int) -> list[int]:
        with self._lock:
            if user_id in self._users:
                self._users.remove(user_id)
            self._users.append(user_id)
            overflow = len(self._users) - self._max_size
            if overflow > 0:
                del self._users[:overflow]
            return list(self._users)

    def snapshot(self) -> list[int]:
        with self._lock:
            return list(self._users)


_active_users = ActiveUserRegistry()


def _error(message: str, status: int):
    return jsonify(error=message), status


def _decode_tags(raw_tags: str) -> list[str]:
    try:
        tags = json.loads(raw_tags)
    except (TypeError, json.JSONDecodeError):
        return []
    return tags if isinstance(tags, list) else []


def _user_response(row) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "tags": _decode_tags(row["tags"]),
    }


@api.get("/health")
def health():
    get_db().execute("SELECT 1").fetchone()
    return jsonify(status="ok")


@api.post("/adduser")
def add_user():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _error("expected_a_json_object", 400)

    name = payload.get("name")
    if not isinstance(name, str) or not name.strip():
        return _error("name_must_be_a_non_empty_string", 400)
    name = name.strip()
    if len(name) > 100:
        return _error("name_must_not_exceed_100_characters", 400)

    tags = payload.get("tags", [])
    if not isinstance(tags, list) or any(
        not isinstance(tag, str) or not tag.strip() or len(tag) > 50 for tag in tags
    ):
        return _error("tags_must_be_a_list_of_non_empty_strings", 400)
    if len(tags) > 20:
        return _error("no_more_than_20_tags_are_allowed", 400)

    normalized_tags = list(dict.fromkeys(tag.strip() for tag in tags))
    if "new" not in normalized_tags:
        normalized_tags.append("new")

    connection = get_db()
    cursor = connection.execute(
        "INSERT INTO users (name, tags) VALUES (?, ?)",
        (name, json.dumps(normalized_tags, ensure_ascii=False)),
    )
    connection.commit()
    return jsonify(status="ok", id=cursor.lastrowid, name=name, tags=normalized_tags), 201


@api.get("/user/<int:uid>")
def get_user(uid: int):
    row = get_db().execute(
        "SELECT id, name, tags FROM users WHERE id = ?", (uid,)
    ).fetchone()
    if row is None:
        return _error("not_found", 404)
    return jsonify(_user_response(row))


@api.route("/activate/<int:uid>", methods=["GET", "POST"])
def activate(uid: int):
    row = get_db().execute("SELECT id FROM users WHERE id = ?", (uid,)).fetchone()
    if row is None:
        return _error("not_found", 404)
    active = _active_users.add(uid)
    return jsonify(status="ok", active=active)


def _slow_task() -> int:
    return sum(number * number for number in range(100_000))


@api.get("/slow")
def slow():
    _executor.submit(_slow_task)
    return jsonify(status="scheduled"), 202


@api.get("/wrong")
def wrong():
    """Retain the lesson's intentional error, but handle it safely."""
    try:
        1 / 0
    except ZeroDivisionError:
        current_app.logger.warning("Intentional division-by-zero demonstration")
        return jsonify(msg="error", detail="division by zero"), 500
    return jsonify(msg="ok")
