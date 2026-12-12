def test_home_page_loads(client):
    assert client.get("/").status_code == 200


def test_health_endpoint(client):
    assert client.get("/api/health").json == {"status": "ok"}
