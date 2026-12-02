"""The corpus-management routes must be closed unless an operator opens them, and no route may be left open by accident."""

import os

os.environ.setdefault("DATABASE_URL", "sqlite://")

import pytest
from fastapi import Depends, FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app.core.auth import get_current_user, require_adapter, require_admin


def gated_app() -> TestClient:
    app = FastAPI()

    @app.post("/protected", dependencies=[Depends(require_admin)])
    def protected():
        return {"ok": True}

    return TestClient(app)


def test_routes_are_closed_when_no_admin_token_is_configured(monkeypatch):
    monkeypatch.delenv("ADMIN_API_TOKEN", raising=False)
    r = gated_app().post("/protected", headers={"Authorization": "Bearer anything"})
    assert r.status_code == 503


def test_wrong_or_missing_token_is_rejected(monkeypatch):
    monkeypatch.setenv("ADMIN_API_TOKEN", "s3cret-token")
    client = gated_app()
    assert client.post("/protected").status_code == 401
    assert client.post("/protected", headers={"Authorization": "Bearer nope"}).status_code == 401
    assert client.post("/protected", headers={"Authorization": "Basic s3cret-token"}).status_code == 401


def test_the_right_token_opens_the_route(monkeypatch):
    monkeypatch.setenv("ADMIN_API_TOKEN", "s3cret-token")
    r = gated_app().post("/protected", headers={"Authorization": "Bearer s3cret-token"})
    assert r.status_code == 200 and r.json() == {"ok": True}


PUBLIC = {"/api/health/"}
ADMIN_PREFIXES = ("/api/ingest", "/api/documents", "/api/dashboard", "/api/query")


def operations():
    """Every (method, path) the app serves under /api, taken from its OpenAPI spec."""
    from app.main import app

    spec = app.openapi()
    ops = [(m.upper(), path) for path, item in spec["paths"].items() for m in item if m in ("get", "post", "put", "patch", "delete")]
    assert len(ops) > 20, "the spec lists too few routes to trust this test"
    return [(m, p) for m, p in ops if p.startswith("/api") and p not in PUBLIC]


def call(method: str, path: str, headers=None):
    from app.main import app

    url = path.replace("{", "x").replace("}", "")
    return TestClient(app).request(method, url, headers=headers or {}, json={} if method in ("POST", "PUT", "PATCH") else None)


def test_no_route_answers_without_credentials(monkeypatch):
    monkeypatch.delenv("ADMIN_API_TOKEN", raising=False)
    monkeypatch.setenv("BACKEND_JWT_SECRET", "x" * 40)
    open_routes = [f"{m} {p} -> {call(m, p).status_code}" for m, p in operations() if call(m, p).status_code not in (401, 403, 503)]
    assert open_routes == [], "routes that answered an unauthenticated request: " + "; ".join(open_routes)


def test_corpus_management_routes_are_closed_without_the_admin_token(monkeypatch):
    monkeypatch.delenv("ADMIN_API_TOKEN", raising=False)
    admin_ops = [(m, p) for m, p in operations() if p.startswith(ADMIN_PREFIXES)]
    assert len(admin_ops) >= 15
    assert all(call(m, p).status_code == 503 for m, p in admin_ops)


def test_a_wrong_admin_token_is_rejected_on_every_corpus_route(monkeypatch):
    monkeypatch.setenv("ADMIN_API_TOKEN", "s3cret-token")
    admin_ops = [(m, p) for m, p in operations() if p.startswith(ADMIN_PREFIXES)]
    assert all(call(m, p, {"Authorization": "Bearer wrong"}).status_code == 401 for m, p in admin_ops)


def test_the_health_route_stays_public():
    assert call("GET", "/api/health/").status_code == 200
