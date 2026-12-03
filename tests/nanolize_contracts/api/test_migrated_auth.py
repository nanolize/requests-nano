"""Authentication through the one-shot request functions, taken over from tests/test_requests.py."""

import pytest

import requests
from requests.auth import HTTPDigestAuth
from requests.compat import urljoin

DIGEST_AUTH_ALGO = ("MD5", "SHA-256", "SHA-512")


@pytest.fixture(autouse=True)
def clean_proxy_environ(monkeypatch):
    """Remove proxy related environment variables for every test."""
    proxy_vars = ("http_proxy", "https_proxy", "no_proxy", "ftp_proxy", "all_proxy")
    for var in proxy_vars:
        monkeypatch.delenv(var, raising=False)
        monkeypatch.delenv(var.upper(), raising=False)


@pytest.fixture
def httpbin_url(httpbin):
    """URL builder for the local httpbin server, with or without the repository's conftest."""
    base = getattr(httpbin, "url", None)
    if base is None:
        base = httpbin()
    base = base.rstrip("/") + "/"

    def inner(*suffix):
        return urljoin(base, "/".join(suffix))

    return inner


def test_basicauth_with_netrc_leak(httpbin_url, tmp_path, monkeypatch):
    url1 = httpbin_url("basic-auth", "user", "pass")
    url = url1[len("http://") :]
    domain = url.split(":")[0]
    url = f"http://example.com:@{url}"

    netrc_file = tmp_path / "netrc"
    netrc_file.write_text(
        "machine example.com\n"
        "login wronguser\n"
        "password wrongpass\n"
        f"machine {domain}\n"
        "login user\n"
        "password pass\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("NETRC", str(netrc_file))

    # Should use netrc
    # Make sure that we don't use the example.com credentials
    # for the request
    r = requests.get(url)
    assert r.status_code == 200


def test_digest_http_200_ok_get(httpbin_url):
    for authtype in DIGEST_AUTH_ALGO:
        auth = HTTPDigestAuth("user", "pass")
        url = httpbin_url("digest-auth", "auth", "user", "pass", authtype, "never")

        r = requests.get(url, auth=auth)
        assert r.status_code == 200

        r = requests.get(url)
        assert r.status_code == 401
        print(r.headers["WWW-Authenticate"])

        s = requests.session()
        s.auth = HTTPDigestAuth("user", "pass")
        r = s.get(url)
        assert r.status_code == 200


def test_digest_auth_returns_cookie(httpbin_url):
    for authtype in DIGEST_AUTH_ALGO:
        url = httpbin_url("digest-auth", "auth", "user", "pass", authtype)
        auth = HTTPDigestAuth("user", "pass")
        r = requests.get(url)
        assert r.cookies["fake"] == "fake_value"

        r = requests.get(url, auth=auth)
        assert r.status_code == 200


def test_digest_stream(httpbin_url):
    for authtype in DIGEST_AUTH_ALGO:
        auth = HTTPDigestAuth("user", "pass")
        url = httpbin_url("digest-auth", "auth", "user", "pass", authtype)

        r = requests.get(url, auth=auth, stream=True)
        assert r.raw.read() != b""

        r = requests.get(url, auth=auth, stream=False)
        assert r.raw.read() == b""


def test_digestauth_wrong_http_401_get(httpbin_url):
    for authtype in DIGEST_AUTH_ALGO:
        auth = HTTPDigestAuth("user", "wrongpass")
        url = httpbin_url("digest-auth", "auth", "user", "pass", authtype)

        r = requests.get(url, auth=auth)
        assert r.status_code == 401

        r = requests.get(url)
        assert r.status_code == 401

        s = requests.session()
        s.auth = auth
        r = s.get(url)
        assert r.status_code == 401


def test_digestauth_quotes_qop_value(httpbin_url):
    for authtype in DIGEST_AUTH_ALGO:
        auth = HTTPDigestAuth("user", "pass")
        url = httpbin_url("digest-auth", "auth", "user", "pass", authtype)

        r = requests.get(url, auth=auth)
        assert '"auth"' in r.request.headers["Authorization"]
