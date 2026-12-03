"""Tests of the one-shot request functions, taken over from tests/test_requests.py.

The timeout argument of requests.get against the local httpbin server. The tests
that leave the server busy with a delayed response stand last.
"""

import pytest
from urllib3.util import Timeout as Urllib3Timeout

import requests
from requests.compat import urljoin
from requests.exceptions import ReadTimeout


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


@pytest.mark.parametrize(
    "timeout, error_text",
    (
        ((3, 4, 5), "(connect, read)"),
        ("foo", "must be an int, float or None"),
    ),
)
def test_invalid_timeout(httpbin, timeout, error_text):
    with pytest.raises(ValueError) as e:
        requests.get(httpbin("get"), timeout=timeout)
    assert error_text in str(e)


@pytest.mark.parametrize(
    "timeout", ((None, 0.1), Urllib3Timeout(connect=None, read=0.1))
)
def test_read_timeout(httpbin, timeout):
    try:
        requests.get(httpbin("delay/10"), timeout=timeout)
        pytest.fail("The recv() request should time out.")
    except ReadTimeout:
        pass


def test_stream_timeout(httpbin):
    try:
        requests.get(httpbin("delay/10"), timeout=2.0)
    except requests.exceptions.Timeout as e:
        assert "Read timed out" in e.args[0].args[0]
