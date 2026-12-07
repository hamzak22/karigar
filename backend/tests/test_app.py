"""App wiring: health, auth guard, error body format, CORS, catalog slice."""

from app.core.security import create_access_token


async def test_health_is_public_and_reports_database(client):
    res = await client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "database": "ok", "version": "0.1.0"}
    assert "Server-Timing" in res.headers


async def test_health_returns_503_when_database_is_down(client, fake_db):
    fake_db.healthy = False
    res = await client.get("/api/health")
    assert res.status_code == 503
    assert res.json()["database"] == "unavailable"


async def test_req_auth_8_missing_token_gives_401_with_error_body(client):
    res = await client.get("/api/categories")
    assert res.status_code == 401
    assert res.json() == {"code": "UNAUTHENTICATED", "message": "Please log in to continue."}
    assert res.headers["WWW-Authenticate"] == "Bearer"


async def test_req_auth_8_invalid_token_gives_401(client):
    res = await client.get("/api/categories", headers={"Authorization": "Bearer nope"})
    assert res.status_code == 401
    assert res.json()["code"] == "SESSION_EXPIRED"


async def test_req_cat_3_catalog_lists_for_any_role(client, customer_headers, worker_headers):
    for headers in (customer_headers, worker_headers):
        res = await client.get("/api/categories", headers=headers)
        assert res.status_code == 200
        assert res.json() == [
            {
                "category_id": 1,
                "name_en": "Plumber",
                "name_roman_urdu": "Nalkay wala",
                "icon_key": "droplets",
            }
        ]
    res = await client.get("/api/cities", headers=customer_headers)
    assert res.json() == [{"city_id": 1, "name": "Islamabad"}]


async def test_req_cat_4_catalog_has_no_write_endpoints(client, customer_headers):
    res = await client.post("/api/categories", headers=customer_headers, json={})
    assert res.status_code == 405
    assert res.json()["code"] == "METHOD_NOT_ALLOWED"


async def test_req_com_5_unknown_route_has_json_error_body(client):
    res = await client.get("/api/does-not-exist")
    assert res.status_code == 404
    assert set(res.json()) == {"code", "message"}


async def test_req_com_3_cors_allows_only_configured_origin(client):
    allowed = await client.options(
        "/api/health",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"
    blocked = await client.options(
        "/api/health",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-origin" not in blocked.headers


async def test_nfr_sec_8_unhandled_errors_hide_internals(app, client, customer_headers):
    async def boom() -> None:
        raise RuntimeError("SELECT * FROM secret_table")

    app.add_api_route("/api/boom", boom)
    from httpx import ASGITransport, AsyncClient

    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        res = await c.get("/api/boom")
    assert res.status_code == 500
    assert "secret_table" not in res.text
    assert res.json()["code"] == "INTERNAL_ERROR"


def test_token_helper_worker_flag():
    assert create_access_token(1, False) != create_access_token(1, True)


async def test_req_auth_1_cities_are_public_for_the_registration_form(client):
    res = await client.get("/api/cities")  # no token: the user has no account yet
    assert res.status_code == 200
    assert res.json() == [{"city_id": 1, "name": "Islamabad"}]
    assert res.headers["Cache-Control"] == "public, max-age=3600"
    assert (await client.get("/api/categories")).status_code == 401  # still signed-in only
