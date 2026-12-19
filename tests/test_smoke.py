def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "database": "connected"}


def test_unknown_route_returns_json_404(client):
    response = client.get("/nope")
    assert response.status_code == 404
    assert response.get_json() == {"error": "Resource not found"}


def test_wrong_method_returns_json_405(client):
    response = client.delete("/health")
    assert response.status_code == 405
    assert "error" in response.get_json()
