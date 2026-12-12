from collections.abc import AsyncIterator

from fastapi.testclient import TestClient

from app.db.session import get_db_session
from app.main import app


class HealthySession:
    async def execute(self, statement: object) -> int:
        return 1


async def override_db_session() -> AsyncIterator[HealthySession]:
    yield HealthySession()


app.dependency_overrides[get_db_session] = override_db_session
client = TestClient(app)


def test_health_endpoint_returns_ok() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_endpoint_checks_database() -> None:
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_root_endpoint_identifies_service() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["name"] == "RelayDesk API"
