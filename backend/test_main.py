"""
Tests for Page Pulse audit endpoint.
Run with: pytest test_main.py -v
"""
from unittest.mock import Mock, patch

import pytest
from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


# ---------- Happy path ----------

def test_audit_valid_html_page():
    """A normal HTML page should return full parsed data."""
    fake_html = """
    <html>
        <head>
            <title>Test Page</title>
            <meta name="description" content="A test page">
        </head>
        <body>
            <h1>Heading One</h1>
            <img src="a.png" alt="has alt">
            <img src="b.png">
            <p>Some sample text content here for word counting purposes.</p>
        </body>
    </html>
    """
    mock_resp = Mock()
    mock_resp.status_code = 200
    mock_resp.headers = {"Content-Type": "text/html"}
    mock_resp.text = fake_html
    mock_resp.url = "https://example.com"

    with patch("main.requests.get", return_value=mock_resp):
        res = client.post("/audit", json={"url": "https://example.com"})

    assert res.status_code == 200
    data = res.json()
    assert data["status_code"] == 200
    assert data["title"] == "Test Page"
    assert data["meta_description"] == "A test page"
    assert data["h1_count"] == 1
    assert data["images_total"] == 2
    assert data["images_missing_alt"] == 1
    assert data["approx_word_count"] > 0
    assert data["final_url"] == "https://example.com"


# ---------- Failure case 1: invalid URL format ----------

def test_audit_rejects_invalid_url_format():
    """A string that isn't a valid URL should be rejected before any network call."""
    res = client.post("/audit", json={"url": "not-a-url"})
    assert res.status_code == 422  # FastAPI validation error


# ---------- Failure case 2: connection error (domain doesn't resolve) ----------

def test_audit_handles_connection_error():
    """Unreachable domains should return a clean 400, not crash."""
    import requests

    with patch("main.requests.get", side_effect=requests.exceptions.ConnectionError()):
        res = client.post("/audit", json={"url": "https://this-does-not-exist-abc123.com"})

    assert res.status_code == 400
    assert "detail" in res.json()


# ---------- Failure case 3: timeout ----------

def test_audit_handles_timeout():
    """Slow/unresponsive servers should return a clean 408, not hang or crash."""
    import requests

    with patch("main.requests.get", side_effect=requests.exceptions.Timeout()):
        res = client.post("/audit", json={"url": "https://slow-site.com"})

    assert res.status_code == 408


# ---------- Failure case 4: non-HTML response ----------

def test_audit_handles_non_html_response():
    """A JSON API response should be flagged, not parsed as HTML."""
    mock_resp = Mock()
    mock_resp.status_code = 200
    mock_resp.headers = {"Content-Type": "application/json"}
    mock_resp.url = "https://api.example.com"

    with patch("main.requests.get", return_value=mock_resp):
        res = client.post("/audit", json={"url": "https://api.example.com"})

    assert res.status_code == 200
    data = res.json()
    assert "error" in data
    assert data["content_type"] == "application/json"
