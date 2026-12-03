"""Plain requests through the one-shot request functions, taken over from tests/test_requests.py."""

import pytest

import requests
from requests.compat import urljoin
from requests.exceptions import (
    InvalidProxyURL,
    InvalidSchema,
    InvalidURL,
    MissingSchema,
)


@pytest.fixture(autouse=True)
def clean_proxy_environ(monkeypatch):
    """Remove proxy related environment variables for every test."""
    proxy_vars = ("http_proxy", "https_proxy", "no_proxy", "ftp_proxy", "all_proxy")
    for var in proxy_vars:
        monkeypatch.delenv(var, raising=False)
        monkeypatch.delenv(var.upper(), raising=False)


def prepare_url(value):
    """URL builder for a local httpbin server, with or without the repository's conftest."""
    base = getattr(value, "url", None)
    if base is None:
        base = value()
    base = base.rstrip("/") + "/"

    def inner(*suffix):
        return urljoin(base, "/".join(suffix))

    return inner


@pytest.fixture
def httpbin_url(httpbin):
    return prepare_url(httpbin)


@pytest.fixture
def httpbin_secure_url(httpbin_secure):
    return prepare_url(httpbin_secure)


@pytest.mark.parametrize(
    "exception, url",
    (
        (MissingSchema, "hiwpefhipowhefopw"),
        (InvalidSchema, "localhost:3128"),
        (InvalidSchema, "localhost.localdomain:3128/"),
        (InvalidSchema, "10.122.1.1:3128/"),
        (InvalidURL, "http://"),
        (InvalidURL, "http://*example.com"),
        (InvalidURL, "http://.example.com"),
    ),
)
def test_invalid_url(exception, url):
    with pytest.raises(exception):
        requests.get(url)


def test_http_200_ok_get_with_params(httpbin_url):
    heads = {"User-agent": "Mozilla/5.0"}

    r = requests.get(httpbin_url("user-agent"), headers=heads)

    assert heads["User-agent"] in r.text
    assert r.status_code == 200


def test_http_200_ok_get_with_mixed_params(httpbin_url):
    heads = {"User-agent": "Mozilla/5.0"}

    r = requests.get(
        httpbin_url("get") + "?test=true", params={"q": "test"}, headers=heads
    )
    assert r.status_code == 200


@pytest.mark.parametrize("key", ("User-agent", "user-agent"))
def test_user_agent_transfers(httpbin_url, key):
    heads = {key: "Mozilla/5.0 (github.com/psf/requests)"}

    r = requests.get(httpbin_url("user-agent"), headers=heads)
    assert heads[key] in r.text


def test_http_200_ok_head(httpbin_url):
    r = requests.head(httpbin_url("get"))
    assert r.status_code == 200


def test_http_200_ok_put(httpbin_url):
    r = requests.put(httpbin_url("put"))
    assert r.status_code == 200


def test_basicauth_tuple_http_200_ok_get(httpbin_url):
    auth = ("user", "pass")
    url = httpbin_url("basic-auth", "user", "pass")

    r = requests.get(url, auth=auth)
    assert r.status_code == 200

    r = requests.get(url)
    assert r.status_code == 401

    s = requests.session()
    s.auth = auth
    r = s.get(url)
    assert r.status_code == 200


def test_proxy_error_on_bad_url(httpbin_url, httpbin_secure_url):
    with pytest.raises(InvalidProxyURL):
        requests.get(httpbin_secure_url(), proxies={"https": "http:/badproxyurl:3128"})

    with pytest.raises(InvalidProxyURL):
        requests.get(httpbin_url(), proxies={"http": "http://:8080"})

    with pytest.raises(InvalidProxyURL):
        requests.get(httpbin_secure_url(), proxies={"https": "https://"})

    with pytest.raises(InvalidProxyURL):
        requests.get(httpbin_url(), proxies={"http": "http:///example.com:8080"})


def test_request_ok_set(httpbin_url):
    r = requests.get(httpbin_url("status", "404"))
    assert not r.ok


def test_status_raising(httpbin_url):
    r = requests.get(httpbin_url("status", "404"))
    with pytest.raises(requests.exceptions.HTTPError):
        r.raise_for_status()

    r = requests.get(httpbin_url("status", "500"))
    assert not r.ok
