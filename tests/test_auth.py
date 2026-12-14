import pytest
import responses

from veryfi import Client
from veryfi.client_base import is_client_scoped_key

DOCUMENT_URL = "https://api.veryfi.com/api/v8/partner/documents/1/"


def test_legacy_apikey_header():
    """Standard (legacy) keys use the `apikey <username>:<key>` Authorization format."""
    client = Client("cid", "secret", "user", "legacykey")
    headers = client._get_headers()
    assert headers["Authorization"] == "apikey user:legacykey"
    assert headers["Client-Id"] == "cid"


def test_bearer_header_without_username():
    """Client-scoped keys (vrfk_ prefix) authenticate as a Bearer token, no username needed."""
    client = Client("cid", "secret", api_key="vrfk_abc123")
    headers = client._get_headers()
    assert headers["Authorization"] == "Bearer vrfk_abc123"
    assert headers["Client-Id"] == "cid"


@pytest.mark.parametrize("username", [None, ""])
def test_bearer_key_accepts_empty_username(username):
    """The constructor must not reject a missing/empty username for a vrfk_ key."""
    client = Client("cid", "secret", username, "vrfk_abc123")
    assert client._get_headers()["Authorization"] == "Bearer vrfk_abc123"


def test_bearer_header_ignores_username():
    """A vrfk_ key still uses Bearer even if a username is provided."""
    client = Client("cid", "secret", "user", "vrfk_xyz")
    headers = client._get_headers()
    assert headers["Authorization"] == "Bearer vrfk_xyz"


@pytest.mark.parametrize("api_key", ["xvrfk_abc123", "VRFK_abc123", "vrfkabc123", " vrfk_abc"])
def test_prefix_must_match_exactly(api_key):
    """Only a key that starts with exactly `vrfk_` is client-scoped; anything else is legacy."""
    client = Client("cid", "secret", "user", api_key)
    assert client._get_headers()["Authorization"] == f"apikey user:{api_key}"
    assert not is_client_scoped_key(api_key)


@pytest.mark.parametrize("api_key", [None, ""])
def test_is_client_scoped_key_handles_empty(api_key):
    assert not is_client_scoped_key(api_key)


@responses.activate
def test_bearer_request_still_sends_client_id_and_signature():
    """Bearer auth only changes Authorization: CLIENT-ID and the HMAC signature are unchanged."""
    responses.add(responses.GET, DOCUMENT_URL, json={"id": 1}, status=200)
    client = Client("cid", "secret", api_key="vrfk_abc123")

    assert client.get_document(1) == {"id": 1}

    sent = responses.calls[0].request.headers
    assert sent["Authorization"] == "Bearer vrfk_abc123"
    assert sent["Client-Id"] == "cid"
    timestamp = int(sent["X-Veryfi-Request-Timestamp"])
    assert sent["X-Veryfi-Request-Signature"] == client._generate_signature({}, timestamp)


@responses.activate
def test_legacy_request_still_sends_client_id_and_signature():
    responses.add(responses.GET, DOCUMENT_URL, json={"id": 1}, status=200)
    client = Client("cid", "secret", "user", "legacykey")

    client.get_document(1)

    sent = responses.calls[0].request.headers
    assert sent["Authorization"] == "apikey user:legacykey"
    assert sent["Client-Id"] == "cid"
    assert "X-Veryfi-Request-Signature" in sent


def test_bearer_key_rejected_on_other_api_versions():
    """The backend only accepts vrfk_ keys on v8, so fail fast at construction."""
    with pytest.raises(ValueError, match=r"Client-scoped \(vrfk_\) API keys only work with API v8"):
        Client("cid", "secret", api_key="vrfk_abc123", api_version="v7")


@responses.activate
def test_bearer_key_works_on_v8():
    responses.add(responses.GET, DOCUMENT_URL, json={"id": 1}, status=200)
    client = Client("cid", "secret", api_key="vrfk_abc123", api_version="v8")
    assert client.get_document(1) == {"id": 1}
    assert responses.calls[0].request.headers["Authorization"] == "Bearer vrfk_abc123"


@responses.activate
def test_legacy_key_still_works_on_v7():
    v7_url = "https://api.veryfi.com/api/v7/partner/documents/1/"
    responses.add(responses.GET, v7_url, json={"id": 1}, status=200)
    client = Client("cid", "secret", "user", "legacykey", api_version="v7")
    assert client.get_document(1) == {"id": 1}
    assert responses.calls[0].request.headers["Authorization"] == "apikey user:legacykey"
