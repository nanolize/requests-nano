"""Tests of the one-shot request functions, taken over from tests/test_requests.py.

Streamed responses of requests.get from the local httpbin server.
"""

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


def test_response_iter_lines(httpbin):
    r = requests.get(httpbin("stream/4"), stream=True)
    assert r.status_code == 200

    it = r.iter_lines()
    next(it)
    assert len(list(it)) == 3


def test_response_context_manager(httpbin):
    with requests.get(httpbin("stream/4"), stream=True) as response:
        assert isinstance(response, requests.Response)

    assert response.raw.closed


@pytest.mark.xfail
def test_response_iter_lines_reentrant(httpbin):
    """Response.iter_lines() is not reentrant safe"""
    r = requests.get(httpbin("stream/4"), stream=True)
    assert r.status_code == 200

    next(r.iter_lines())
    assert len(list(r.iter_lines())) == 3
