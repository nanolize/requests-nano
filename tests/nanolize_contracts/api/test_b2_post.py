"""Tests of the one-shot request functions, taken over from tests/test_requests.py.

POST requests with bodies, files and JSON against the local httpbin server.
"""

import io
import json
import tempfile

import pytest

import requests
from requests.compat import urljoin


def prepare_url(value):
    # The plug-in's fixture gives a server with a ``url``; a conftest.py of the
    # project may already have wrapped it into a function that joins suffixes.
    if hasattr(value, "url"):
        base = value.url.rstrip("/") + "/"
    else:
        base = value()

    def inner(*suffix):
        return urljoin(base, "/".join(suffix))

    return inner


@pytest.fixture(autouse=True)
def clean_proxy_environ(monkeypatch):
    """Remove proxy related environment variables for every test."""
    proxy_vars = ("http_proxy", "https_proxy", "no_proxy", "ftp_proxy", "all_proxy")
    for var in proxy_vars:
        monkeypatch.delenv(var, raising=False)
        monkeypatch.delenv(var.upper(), raising=False)


@pytest.fixture
def httpbin(httpbin):
    return prepare_url(httpbin)


def test_different_encodings_dont_break_post(httpbin):
    with open(__file__, "rb") as f:
        r = requests.post(
            httpbin("post"),
            data={"stuff": json.dumps({"a": 123})},
            params={"blah": "asdf1234"},
            files={"file": ("test_requests.py", f)},
        )
    assert r.status_code == 200


def test_post_named_tempfile(httpbin):
    with tempfile.NamedTemporaryFile(mode="w+") as f:
        f.write("named temp file contents\n")
        f.seek(0)
        r = requests.post(
            httpbin("post"),
            files={"file": f},
        )
    assert r.status_code == 200
    assert r.json()["files"]["file"] == "named temp file contents\n"


def test_post_getattr_proxy_read_only(httpbin):

    class ReadProxy:
        def __init__(self):
            self.wrapped = io.BytesIO(b"streamed body")

        def __getattr__(self, name):
            if name == "__iter__":
                raise AttributeError(name)
            return getattr(self.wrapped, name)

    r = requests.post(httpbin("post"), data=ReadProxy())
    assert r.status_code == 200
    assert r.json()["data"] == "streamed body"


@pytest.mark.parametrize(
    "data",
    (
        {"stuff": "ëlïxr"},
        {"stuff": "ëlïxr".encode()},
        {"stuff": "elixr"},
        {"stuff": b"elixr"},
    ),
)
def test_unicode_multipart_post(httpbin, data):
    with open(__file__, "rb") as f:
        r = requests.post(
            httpbin("post"),
            data=data,
            files={"file": ("test_requests.py", f)},
        )
    assert r.status_code == 200


def test_unicode_method_name(httpbin):
    with open(__file__, "rb") as f:
        files = {"file": f}
        r = requests.request(
            method="POST",
            url=httpbin("post"),
            files=files,
        )
    assert r.status_code == 200


def test_custom_content_type(httpbin):
    with open(__file__, "rb") as f1:
        with open(__file__, "rb") as f2:
            data = {"stuff": json.dumps({"a": 123})}
            files = {
                "file1": ("test_requests.py", f1),
                "file2": ("test_requests", f2, "text/py-content-type"),
            }
            r = requests.post(httpbin("post"), data=data, files=files)
    assert r.status_code == 200
    assert b"text/py-content-type" in r.request.body


def test_getattr_proxy_stream_follows_redirect(httpbin):
    """Ensure stream wrappers that don't implement __iter__ directly are still detected."""

    class AttrProxy:
        def __init__(self):
            self.wrapped = io.BytesIO(b"data")

        def __getattr__(self, name):
            return getattr(self.wrapped, name)

    r = requests.post(
        httpbin("redirect-to?url=/post&status_code=307"), data=AttrProxy()
    )
    assert r.json()["data"] == "data"


def test_json_param_post_content_type_works(httpbin):
    r = requests.post(httpbin("post"), json={"life": 42})
    assert r.status_code == 200
    assert "application/json" in r.request.headers["Content-Type"]
    assert {"life": 42} == r.json()["json"]
