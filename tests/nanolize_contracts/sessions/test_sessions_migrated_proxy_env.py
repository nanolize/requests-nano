"""Original tests that a session reads the proxy from the environment."""

import pytest

import requests
from requests.compat import urljoin
from requests.exceptions import ProxyError

PROXY_VARS = ("http_proxy", "https_proxy", "no_proxy", "ftp_proxy", "all_proxy")

# This is to avoid waiting the timeout of using TARPIT
INVALID_PROXY = "http://localhost:1"


@pytest.fixture(autouse=True)
def clean_proxy_environ(monkeypatch):
    for var in PROXY_VARS:
        monkeypatch.delenv(var, raising=False)
        monkeypatch.delenv(var.upper(), raising=False)


@pytest.fixture
def httpbin_url(httpbin):
    base = getattr(httpbin, "url", None)
    if base is None:
        return httpbin
    base = base.rstrip("/") + "/"

    def inner(*suffix):
        return urljoin(base, "/".join(suffix))

    return inner


def test_respect_proxy_env_on_send_self_prepared_request(httpbin_url, monkeypatch):
    monkeypatch.setenv("http_proxy", INVALID_PROXY)
    with pytest.raises(ProxyError):
        session = requests.Session()
        request = requests.Request("GET", httpbin_url())
        session.send(request.prepare())


def test_respect_proxy_env_on_send_session_prepared_request(httpbin_url, monkeypatch):
    monkeypatch.setenv("http_proxy", INVALID_PROXY)
    with pytest.raises(ProxyError):
        session = requests.Session()
        request = requests.Request("GET", httpbin_url())
        prepared = session.prepare_request(request)
        session.send(prepared)


def test_respect_proxy_env_on_send_with_redirects(httpbin_url, monkeypatch):
    monkeypatch.setenv("http_proxy", INVALID_PROXY)
    with pytest.raises(ProxyError):
        session = requests.Session()
        url = httpbin_url("redirect/1")
        request = requests.Request("GET", url)
        session.send(request.prepare())


def test_respect_proxy_env_on_get(httpbin_url, monkeypatch):
    monkeypatch.setenv("http_proxy", INVALID_PROXY)
    with pytest.raises(ProxyError):
        session = requests.Session()
        session.get(httpbin_url())


def test_respect_proxy_env_on_request(httpbin_url, monkeypatch):
    monkeypatch.setenv("http_proxy", INVALID_PROXY)
    with pytest.raises(ProxyError):
        session = requests.Session()
        session.request(method="GET", url=httpbin_url())
