"""Credentials of a netrc file with the one-shot request functions, after tests/test_requests.py."""

import pytest

import requests
from requests.compat import urljoin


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


def test_basicauth_with_netrc(httpbin_url, tmp_path, monkeypatch):
    # The original puts a function in the place of requests.sessions.get_netrc_auth
    # that always returns ("user", "pass"); here the same credentials come from
    # a netrc file, which is how a user supplies them.
    wrong_auth = ("wronguser", "wrongpass")
    url = httpbin_url("basic-auth", "user", "pass")
    domain = url[len("http://") :].split(":")[0]

    netrc_file = tmp_path / "netrc"
    netrc_file.write_text(
        f"machine {domain}\nlogin user\npassword pass\n", encoding="utf-8"
    )
    monkeypatch.setenv("NETRC", str(netrc_file))

    # Should use netrc and work.
    r = requests.get(url)
    assert r.status_code == 200

    # Given auth should override and fail.
    r = requests.get(url, auth=wrong_auth)
    assert r.status_code == 401

    s = requests.session()

    # Should use netrc and work.
    r = s.get(url)
    assert r.status_code == 200

    # Given auth should override and fail.
    s.auth = wrong_auth
    r = s.get(url)
    assert r.status_code == 401
