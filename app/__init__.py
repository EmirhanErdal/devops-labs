"""Small Flask API used to practise packaging and deployment.

Endpoints
---------
GET    /health               liveness / readiness check
GET    /users                list users
POST   /users                add a user  {"name": str, "age": int, "city": str}
GET    /users/<name>         get one user
DELETE /users/<name>         delete a user
GET    /cities               distinct cities of all users
GET    /facts/cats?count=N   N cat facts from a public API (1-10)
GET    /facts/random         one random fact from a public API
"""

from __future__ import annotations

import os
import socket

from flask import Flask, jsonify, request

from . import facts
from .storage import UserStore

__version__ = "1.0.0"


def create_app(data_file: str | None = None) -> Flask:
    app = Flask(__name__)
    store = UserStore(data_file or os.environ.get("DATA_FILE", "data/users.csv"))

    def error(message: str, status: int):
        return jsonify(error=message), status

    @app.get("/health")
    def health():
        return jsonify(status="ok", version=__version__, host=socket.gethostname())

    @app.get("/users")
    def list_users():
        return jsonify(data=store.all())

    @app.post("/users")
    def add_user():
        body = request.get_json(silent=True) or {}
        name = str(body.get("name", "")).strip()
        city = str(body.get("city", "")).strip()
        try:
            age = int(body.get("age"))
        except (TypeError, ValueError):
            return error("age must be an integer", 400)
        if not name or not city:
            return error("name and city are required", 400)
        if not 0 <= age <= 150:
            return error("age must be between 0 and 150", 400)
        user = {"name": name, "age": age, "city": city}
        if not store.add(user):
            return error(f"user {name!r} already exists", 409)
        return jsonify(data=user), 201

    @app.get("/users/<name>")
    def get_user(name: str):
        user = store.get(name)
        return jsonify(data=user) if user else error("user not found", 404)

    @app.delete("/users/<name>")
    def delete_user(name: str):
        return ("", 204) if store.delete(name) else error("user not found", 404)

    @app.get("/cities")
    def cities():
        return jsonify(data=store.cities())

    @app.get("/facts/cats")
    def cat_facts():
        raw = request.args.get("count", "1")
        count = int(raw) if raw.isdigit() else 0
        if not 1 <= count <= 10:
            return error("count must be between 1 and 10", 400)
        try:
            return jsonify(data=facts.cat_facts(count))
        except facts.UpstreamError:
            return error("upstream service unavailable", 502)

    @app.get("/facts/random")
    def random_fact():
        try:
            return jsonify(data=facts.random_fact())
        except facts.UpstreamError:
            return error("upstream service unavailable", 502)

    return app
