"""Migrated from tests/test_requests.py::TestPreparingURLs.

A response that ``requests.get`` returns for a body that is no JSON, from
the local httpbin server of pytest-httpbin, as the original tests use it.
"""

import pytest

import requests
from requests.compat import JSONDecodeError, urljoin
from requests.exceptions import RequestException


@pytest.fixture(autouse=True)
def clean_proxy_environ(monkeypatch):
    """Remove proxy related environment variables for every test."""
    proxy_vars = ("http_proxy", "https_proxy", "no_proxy", "ftp_proxy", "all_proxy")
    for var in proxy_vars:
        monkeypatch.delenv(var, raising=False)
        monkeypatch.delenv(var.upper(), raising=False)


@pytest.fixture
def httpbin(httpbin):
    # tests/conftest.py already turns the server of pytest-httpbin into a
    # function that builds URLs; do the same here when it has not.
    base = getattr(httpbin, "url", None)
    if base is None:
        return httpbin

    # Issue #1483: Make sure the URL always has a trailing slash
    httpbin_url = base.rstrip("/") + "/"

    def inner(*suffix):
        return urljoin(httpbin_url, "/".join(suffix))

    return inner


class TestPreparingURLs:
    def test_json_decode_compatibility(self, httpbin):
        r = requests.get(httpbin("bytes/20"))
        with pytest.raises(requests.exceptions.JSONDecodeError) as excinfo:
            r.json()
        assert isinstance(excinfo.value, RequestException)
        assert isinstance(excinfo.value, JSONDecodeError)
        assert r.text not in str(excinfo.value)

    def test_json_decode_persists_doc_attr(self, httpbin):
        r = requests.get(httpbin("bytes/20"))
        with pytest.raises(requests.exceptions.JSONDecodeError) as excinfo:
            r.json()
        assert excinfo.value.doc == r.text
