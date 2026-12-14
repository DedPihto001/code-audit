"""Application factory and shared error handlers."""

import os
from pathlib import Path

from flask import Flask, jsonify


def create_app(test_config: dict | None = None) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        DATABASE_PATH=os.getenv(
            "DATABASE_PATH", str(Path(app.instance_path) / "users.db")
        ),
        PASSWORDS_PATH=os.getenv(
            "PASSWORDS_PATH", str(Path(app.instance_path) / "passwords.txt")
        ),
    )
    if test_config:
        app.config.update(test_config)

    Path(app.config["DATABASE_PATH"]).parent.mkdir(parents=True, exist_ok=True)
    Path(app.config["PASSWORDS_PATH"]).parent.mkdir(parents=True, exist_ok=True)

    from . import db

    db.init_app(app)

    from .routes import api

    app.register_blueprint(api)

    @app.errorhandler(400)
    def bad_request(_error):
        return jsonify(error="bad_request"), 400

    @app.errorhandler(404)
    def not_found(_error):
        return jsonify(error="not_found"), 404

    @app.errorhandler(405)
    def method_not_allowed(_error):
        return jsonify(error="method_not_allowed"), 405

    @app.errorhandler(500)
    def internal_error(_error):
        return jsonify(error="internal_server_error"), 500

    return app
