import responses
import requests

from veryfi.errors import BadRequest, InternalError, ServiceUnavailable, VeryfiClientError
from veryfi import Client
import pytest


@responses.activate
def test_bad_request():
    url = f"{Client.BASE_URL}v8/partner/documents"
    responses.add(
        responses.POST,
        url,
        json={"status": "fail", "error": "Bad or missing parameters"},
        status=400,
    )
    response = requests.post(url)

    with pytest.raises(BadRequest, match="400, Bad or missing parameters") as e:
        raise VeryfiClientError.from_response(response)


@responses.activate
def test_not_found():
    url = f"{Client.BASE_URL}v7/partner/documents"
    responses.add(
        responses.PUT,
        url,
        json={"status": "fail", "error": "Document not found"},
        status=404,
    )
    response = requests.put(url)

    with pytest.raises(VeryfiClientError, match="404, Document not found") as e:
        raise VeryfiClientError.from_response(response)


@responses.activate
def test_non_json_error_response():
    url = f"{Client.BASE_URL}v8/partner/documents"
    html_body = "<html>503 Service Temporarily Unavailable</html>"
    responses.add(
        responses.GET,
        url,
        body=html_body,
        content_type="text/html",
        status=503,
    )
    response = requests.get(url)

    exc = VeryfiClientError.from_response(response)
    assert isinstance(exc, ServiceUnavailable)
    assert exc.status == 503
    assert exc.error == html_body
    assert str(exc) == f"503, {html_body}"


@responses.activate
def test_empty_error_response_falls_back_to_reason():
    url = f"{Client.BASE_URL}v8/partner/documents"
    responses.add(
        responses.GET,
        url,
        body="",
        content_type="text/plain",
        status=502,
    )
    response = requests.get(url)

    exc = VeryfiClientError.from_response(response)
    assert isinstance(exc, VeryfiClientError)
    assert exc.status == 502
    assert str(exc).startswith("502")


@responses.activate
def test_non_dict_json_error_response():
    url = f"{Client.BASE_URL}v8/partner/documents"
    responses.add(
        responses.GET,
        url,
        json=["upstream error"],
        status=500,
    )
    response = requests.get(url)

    exc = VeryfiClientError.from_response(response)
    assert isinstance(exc, InternalError)
    assert exc.status == 500


@responses.activate
def test_json_error_without_error_field():
    url = f"{Client.BASE_URL}v8/partner/documents"
    responses.add(
        responses.GET,
        url,
        json={"status": "fail", "code": "invalid"},
        status=400,
    )
    response = requests.get(url)

    exc = VeryfiClientError.from_response(response)
    assert isinstance(exc, BadRequest)
    assert exc.status == 400
    assert exc.code == "invalid"
    assert exc.error is None
    assert str(exc) == "400"
