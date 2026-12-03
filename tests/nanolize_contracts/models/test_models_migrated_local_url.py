"""Original tests of tests/test_requests.py that only take a URL from the
``httpbin`` fixture and never send the request.

The fixture gives ``http://127.0.0.1:<port>/<suffix>`` for a local server on a
port chosen at random; no request is sent to it by these tests, so the helper
below gives a URL of the same form with a fixed port and starts no server.
"""

import io

import pytest

import requests


def httpbin(*suffix):
    return "http://127.0.0.1:8080/" + "/".join(suffix)


@pytest.mark.parametrize("method", ("GET", "HEAD"))
def test_no_content_length(method):
    req = requests.Request(method, httpbin(method.lower())).prepare()
    assert "Content-Length" not in req.headers


@pytest.mark.parametrize("method", ("POST", "PUT", "PATCH", "OPTIONS"))
def test_no_body_content_length(method):
    req = requests.Request(method, httpbin(method.lower())).prepare()
    assert req.headers["Content-Length"] == "0"


@pytest.mark.parametrize("method", ("POST", "PUT", "PATCH", "OPTIONS"))
def test_empty_content_length(method):
    req = requests.Request(method, httpbin(method.lower()), data="").prepare()
    assert req.headers["Content-Length"] == "0"


def test_override_content_length():
    headers = {"Content-Length": "not zero"}
    r = requests.Request("POST", httpbin("post"), headers=headers).prepare()
    assert "Content-Length" in r.headers
    assert r.headers["Content-Length"] == "not zero"


def test_form_encoded_post_query_multivalued_element():
    r = requests.Request(
        method="POST", url=httpbin("post"), data=dict(test=["foo", "baz"])
    )
    prep = r.prepare()
    assert prep.body == "test=foo&test=baz"


def test_header_keys_are_native():
    headers = {"unicode": "blah", b"byte": "blah"}
    r = requests.Request("GET", httpbin("get"), headers=headers)
    p = r.prepare()

    # This is testing that they are builtin strings. A bit weird, but there
    # we go.
    assert "unicode" in p.headers.keys()
    assert "byte" in p.headers.keys()


@pytest.mark.parametrize("files", ("foo", b"foo", bytearray(b"foo")))
def test_can_send_objects_with_files(files):
    data = {"a": "this is a string"}
    files = {"b": files}
    r = requests.Request("POST", httpbin("post"), data=data, files=files)
    p = r.prepare()
    assert "multipart/form-data" in p.headers["Content-Type"]


def test_can_send_file_object_with_non_string_filename():
    f = io.BytesIO()
    f.name = 2
    r = requests.Request("POST", httpbin("post"), files={"f": f})
    p = r.prepare()

    assert "multipart/form-data" in p.headers["Content-Type"]


def test_autoset_header_values_are_native():
    data = "this is a string"
    length = "16"
    req = requests.Request("POST", httpbin("post"), data=data)
    p = req.prepare()

    assert p.headers["Content-Length"] == length


def test_json_param_post_should_not_override_data_param():
    r = requests.Request(
        method="POST",
        url=httpbin("post"),
        data={"stuff": "elixr"},
        json={"music": "flute"},
    )
    prep = r.prepare()
    assert "stuff=elixr" == prep.body


def test_empty_stream_with_auth_does_not_set_content_length_header():
    """Ensure that a byte stream with size 0 will not set both a Content-Length
    and Transfer-Encoding header.
    """
    auth = ("user", "pass")
    url = httpbin("post")
    file_obj = io.BytesIO(b"")
    r = requests.Request("POST", url, auth=auth, data=file_obj)
    prepared_request = r.prepare()
    assert "Transfer-Encoding" in prepared_request.headers
    assert "Content-Length" not in prepared_request.headers


def test_stream_with_auth_does_not_set_transfer_encoding_header():
    """Ensure that a byte stream with size > 0 will not set both a Content-Length
    and Transfer-Encoding header.
    """
    auth = ("user", "pass")
    url = httpbin("post")
    file_obj = io.BytesIO(b"test data")
    r = requests.Request("POST", url, auth=auth, data=file_obj)
    prepared_request = r.prepare()
    assert "Transfer-Encoding" not in prepared_request.headers
    assert "Content-Length" in prepared_request.headers


def test_chunked_upload_does_not_set_content_length_header():
    """Ensure that requests with a generator body stream using
    Transfer-Encoding: chunked, not a Content-Length header.
    """
    data = (i for i in [b"a", b"b", b"c"])
    url = httpbin("post")
    r = requests.Request("POST", url, data=data)
    prepared_request = r.prepare()
    assert "Transfer-Encoding" in prepared_request.headers
    assert "Content-Length" not in prepared_request.headers
