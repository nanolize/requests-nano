"""Tests of the one-shot request functions, taken over from tests/test_requests.py.

Requests to the local TLS httpbin server of pytest-httpbin.
"""

import pytest

import requests
from requests.compat import urljoin
from requests.exceptions import SSLError as RequestsSSLError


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


@pytest.fixture
def httpbin_secure(httpbin_secure):
    return prepare_url(httpbin_secure)


def test_pyopenssl_redirect(httpbin_secure, httpbin_ca_bundle):
    requests.get(httpbin_secure("status", "301"), verify=httpbin_ca_bundle)


def test_invalid_ca_certificate_path(httpbin_secure):
    INVALID_PATH = "/garbage"
    with pytest.raises(IOError) as e:
        requests.get(httpbin_secure(), verify=INVALID_PATH)
    assert (
        str(e.value)
        == f"Could not find a suitable TLS CA certificate bundle, invalid path: {INVALID_PATH}"
    )


def test_invalid_ssl_certificate_files(httpbin_secure):
    INVALID_PATH = "/garbage"
    with pytest.raises(IOError) as e:
        requests.get(httpbin_secure(), cert=INVALID_PATH)
    assert (
        str(e.value)
        == f"Could not find the TLS certificate file, invalid path: {INVALID_PATH}"
    )

    with pytest.raises(IOError) as e:
        requests.get(httpbin_secure(), cert=(".", INVALID_PATH))
    assert str(e.value) == (
        f"Could not find the TLS key file, invalid path: {INVALID_PATH}"
    )


def test_certificate_failure(httpbin_secure):
    """
    When underlying SSL problems occur, an SSLError is raised.
    """
    with pytest.raises(RequestsSSLError):
        # Our local httpbin does not have a trusted CA, so this call will
        # fail if we use our default trust bundle.
        requests.get(httpbin_secure("status", "200"))


def test_auth_is_stripped_on_http_downgrade(httpbin, httpbin_secure, httpbin_ca_bundle):
    r = requests.get(
        httpbin_secure("redirect-to"),
        params={"url": httpbin("get")},
        auth=("user", "pass"),
        verify=httpbin_ca_bundle,
    )
    assert r.history[0].request.headers["Authorization"]
    assert "Authorization" not in r.request.headers
