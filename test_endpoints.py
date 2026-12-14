"""Smoke-test every API endpoint against a running service."""

import json
import os
import sys
import uuid
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:8080").rstrip("/")
failures = 0


def check(method, path, expected_status, payload=None):
    global failures
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = Request(
        BASE_URL + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"} if data else {},
    )
    try:
        with urlopen(request, timeout=10) as response:
            status = response.status
            body = response.read().decode("utf-8")
    except HTTPError as error:
        status = error.code
        body = error.read().decode("utf-8")

    passed = status == expected_status
    failures += 0 if passed else 1
    print(f"{'PASS' if passed else 'FAIL'} {method:4} {path:24} -> {status} {body}")
    if not passed:
        raise RuntimeError(f"Expected {expected_status}, got {status}")
    return json.loads(body) if body else None


try:
    check("GET", "/health", 200)
    name = f"smoke-{uuid.uuid4().hex[:8]}"
    created = check("POST", "/adduser", 201, {"name": name, "tags": ["smoke"]})
    user_id = created["id"]
    check("POST", "/adduser", 400, {"name": ""})
    check("GET", f"/user/{user_id}", 200)
    check("GET", "/user/999999999", 404)
    check("POST", f"/activate/{user_id}", 200)
    check("GET", f"/activate/{user_id}", 200)
    check("GET", "/slow", 202)
    check("GET", "/wrong", 500)
    check("GET", "/adduser", 405)
except Exception as error:
    print(f"Smoke test failed: {error}", file=sys.stderr)
    sys.exit(1)

print("All endpoint checks passed.")
