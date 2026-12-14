"""Rules about how the code is put together, which no feature test would notice."""

import re
from pathlib import Path

import httpx
from pydantic import SecretStr

from app.core.config import get_settings
from app.main import create_app

APP = Path(__file__).resolve().parents[1] / "app"
SQL = re.compile(r"\b(SELECT\s.+\sFROM|INSERT INTO|UPDATE\s+\w+\s+SET|DELETE FROM)\b", re.S)


def _sources(layer: str) -> dict[str, str]:
    return {p.name: p.read_text(encoding="utf-8") for p in (APP / layer).glob("*.py")}


def test_nfr_mnt_1_sql_only_in_repositories():
    for layer in ("routers", "services", "schemas"):
        assert [name for name, code in _sources(layer).items() if SQL.search(code)] == []


def test_nfr_mnt_1_services_and_repositories_know_nothing_of_http():
    for layer in ("services", "repositories"):
        found = [n for n, code in _sources(layer).items() if re.search(r"import.*fastapi", code)]
        found += [n for n, code in _sources(layer).items() if "from fastapi" in code]
        assert found == []


async def test_nfr_mnt_3_every_endpoint_is_in_the_openapi_document(client):
    doc = (await client.get("/openapi.json")).json()
    operations = [op for path in doc["paths"].values() for op in path.values()]
    assert len(operations) >= 30
    for op in operations:
        assert op["tags"], op["operationId"]
        assert op["responses"], op["operationId"]


async def test_req_com_1_plain_http_is_refused_in_production():
    settings = get_settings().model_copy(
        update={"app_env": "prod", "database_url": SecretStr("postgresql://unused@localhost/x")}
    )
    transport = httpx.ASGITransport(app=create_app(settings))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        res = await c.get("/api/cities", headers={"X-Forwarded-Proto": "http"})
    assert res.status_code in (301, 307, 308)
    assert res.headers["location"].startswith("https://")
