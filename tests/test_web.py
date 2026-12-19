def test_chat_page_is_served(client):
    resp = client.get("/chat")
    assert resp.status_code == 200
    assert resp.mimetype == "text/html"
    body = resp.get_data(as_text=True)
    assert "Team Task Chatbot" in body
    assert "/api/chatbot/ask" in body


def test_chat_page_needs_no_token(client):
    assert client.get("/chat").status_code == 200


def test_unknown_page_still_returns_json_404(client):
    resp = client.get("/no-such-page")
    assert resp.status_code == 404
    assert resp.get_json() == {"error": "Resource not found"}
