"""GET /health: 200 when the database is reachable, 503 when it is not."""

from __future__ import annotations

from contextlib import contextmanager

from fastapi.testclient import TestClient

from api.main import app


def test_health_ok():
    resp = TestClient(app).get("/health")
    assert resp.status_code == 200
    assert resp.json()["db"] == "ok"


def test_health_reports_database_failure(monkeypatch):
    @contextmanager
    def broken():
        raise OSError("disk error")
        yield

    monkeypatch.setattr("infrastructure.database.connection.get_connection", broken)
    resp = TestClient(app).get("/health")
    assert resp.status_code == 503
    assert resp.json()["status"] == "degraded"
