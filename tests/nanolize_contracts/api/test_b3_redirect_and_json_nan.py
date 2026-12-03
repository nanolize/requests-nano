"""Migrated from tests/test_requests.py::TestPreparingURLs.

The one-shot functions ``requests.get`` and ``requests.post`` against the
local httpbin server of pytest-httpbin, as the original tests use it.
"""

import pytest

import requests
from requests.compat import urljoin
from requests.exceptions import InvalidURL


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
    @pytest.mark.parametrize("url, exception", (("http://:1", InvalidURL),))
    def test_redirecting_to_bad_url(self, httpbin, url, exception):
        with pytest.raises(exception):
            requests.get(httpbin("redirect-to"), params={"url": url})

    def test_post_json_nan(self, httpbin):
        data = {"foo": float("nan")}
        with pytest.raises(requests.exceptions.InvalidJSONError):
            requests.post(httpbin("post"), json=data)
