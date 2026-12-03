"""Tests of the one-shot request functions, taken over from tests/test_requests.py.

GET and PUT requests against the local httpbin server of pytest-httpbin.
"""

import pickle

import pytest
from urllib3.util import Timeout as Urllib3Timeout

import requests
from requests.compat import urljoin, urlparse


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


def test_decompress_gzip(httpbin):
    r = requests.get(httpbin("gzip"))
    r.content.decode("ascii")


@pytest.mark.parametrize(
    "url, params",
    (
        ("/get", {"foo": "føø"}),
        ("/get", {"føø": "føø"}),
        ("/get", {"føø": "føø"}),
        ("/get", {"foo": "foo"}),
        ("ø", {"foo": "foo"}),
    ),
)
def test_unicode_get(httpbin, url, params):
    requests.get(httpbin(url), params=params)


def test_unicode_header_name(httpbin):
    requests.put(
        httpbin("put"),
        headers={"Content-Type": "application/octet-stream"},
        data="\xff",
    )  # compat.str is unicode.


def test_http_with_certificate(httpbin):
    r = requests.get(httpbin(), cert=".")
    assert r.status_code == 200


def test_urlencoded_get_query_multivalued_param(httpbin):
    r = requests.get(httpbin("get"), params={"test": ["foo", "baz"]})
    assert r.status_code == 200
    assert r.url == httpbin("get?test=foo&test=baz")


def test_time_elapsed_blank(httpbin):
    r = requests.get(httpbin("get"))
    td = r.elapsed
    total_seconds = (
        td.microseconds + (td.seconds + td.days * 24 * 3600) * 10**6
    ) / 10**6
    assert total_seconds > 0.0


def test_request_and_response_are_pickleable(httpbin):
    r = requests.get(httpbin("get"))

    # verify we can pickle the original request
    assert pickle.loads(pickle.dumps(r.request))

    # verify we can pickle the response and that we have access to
    # the original request.
    pr = pickle.loads(pickle.dumps(r))
    assert r.request.url == pr.request.url
    assert r.request.headers == pr.request.headers


def test_uppercase_scheme_redirect(httpbin):
    parts = urlparse(httpbin("html"))
    url = "HTTP://" + parts.netloc + parts.path
    r = requests.get(httpbin("redirect-to"), params={"url": url})
    assert r.status_code == 200
    assert r.url.lower() == url.lower()


def test_auth_is_retained_for_redirect_on_host(httpbin):
    r = requests.get(httpbin("redirect/1"), auth=("user", "pass"))
    h1 = r.history[0].request.headers["Authorization"]
    h2 = r.request.headers["Authorization"]

    assert h1 == h2


def test_requests_history_is_saved(httpbin):
    r = requests.get(httpbin("redirect/5"))
    total = r.history[-1].history
    i = 0
    for item in r.history:
        assert item.history == total[0:i]
        i += 1


@pytest.mark.parametrize("timeout", (None, Urllib3Timeout(connect=None, read=None)))
def test_none_timeout(httpbin, timeout):
    """Check that you can set None as a valid timeout value.

    To actually test this behavior, we'd want to check that setting the
    timeout to None actually lets the request block past the system default
    timeout. However, this would make the test suite unbearably slow.
    Instead we verify that setting the timeout to None does not prevent the
    request from succeeding.
    """
    r = requests.get(httpbin("get"), timeout=timeout)
    assert r.status_code == 200


def test_encoded_methods(httpbin):
    """See: https://github.com/psf/requests/issues/2316"""
    r = requests.request(b"GET", httpbin("get"))
    assert r.ok
