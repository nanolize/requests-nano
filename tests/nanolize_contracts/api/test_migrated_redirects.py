"""Redirect behavior of the one-shot request functions, taken over from tests/test_requests.py."""

import io

import pytest

import requests
from requests.compat import urljoin
from requests.exceptions import TooManyRedirects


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


def test_http_302_allow_redirect_get(httpbin_url):
    r = requests.get(httpbin_url("redirect", "1"))
    assert r.status_code == 200
    assert r.history[0].status_code == 302
    assert r.history[0].is_redirect


def test_redirect_history_no_self_reference(httpbin_url):
    r = requests.get(httpbin_url("redirect", "3"))
    assert r.status_code == 200
    assert len(r.history) == 3
    for i, resp in enumerate(r.history):
        assert resp not in resp.history
        assert resp.history == r.history[:i]


def test_http_307_allow_redirect_post(httpbin_url):
    r = requests.post(
        httpbin_url("redirect-to"),
        data="test",
        params={"url": "post", "status_code": 307},
    )
    assert r.status_code == 200
    assert r.history[0].status_code == 307
    assert r.history[0].is_redirect
    assert r.json()["data"] == "test"


def test_http_307_allow_redirect_post_with_seekable(httpbin_url):
    byte_str = b"test"
    r = requests.post(
        httpbin_url("redirect-to"),
        data=io.BytesIO(byte_str),
        params={"url": "post", "status_code": 307},
    )
    assert r.status_code == 200
    assert r.history[0].status_code == 307
    assert r.history[0].is_redirect
    assert r.json()["data"] == byte_str.decode("utf-8")


def test_http_302_too_many_redirects(httpbin_url):
    try:
        requests.get(httpbin_url("relative-redirect", "50"))
    except TooManyRedirects as e:
        url = httpbin_url("relative-redirect", "20")
        assert e.request.url == url
        assert e.response.url == url
        assert len(e.response.history) == 30
    else:
        pytest.fail("Expected redirect to raise TooManyRedirects but it did not")


def test_http_301_changes_post_to_get(httpbin_url):
    r = requests.post(httpbin_url("status", "301"))
    assert r.status_code == 200
    assert r.request.method == "GET"
    assert r.history[0].status_code == 301
    assert r.history[0].is_redirect


def test_http_301_doesnt_change_head_to_get(httpbin_url):
    r = requests.head(httpbin_url("status", "301"), allow_redirects=True)
    print(r.content)
    assert r.status_code == 200
    assert r.request.method == "HEAD"
    assert r.history[0].status_code == 301
    assert r.history[0].is_redirect


def test_http_302_changes_post_to_get(httpbin_url):
    r = requests.post(httpbin_url("status", "302"))
    assert r.status_code == 200
    assert r.request.method == "GET"
    assert r.history[0].status_code == 302
    assert r.history[0].is_redirect


def test_http_302_doesnt_change_head_to_get(httpbin_url):
    r = requests.head(httpbin_url("status", "302"), allow_redirects=True)
    assert r.status_code == 200
    assert r.request.method == "HEAD"
    assert r.history[0].status_code == 302
    assert r.history[0].is_redirect


def test_http_303_changes_post_to_get(httpbin_url):
    r = requests.post(httpbin_url("status", "303"))
    assert r.status_code == 200
    assert r.request.method == "GET"
    assert r.history[0].status_code == 303
    assert r.history[0].is_redirect


def test_http_303_doesnt_change_head_to_get(httpbin_url):
    r = requests.head(httpbin_url("status", "303"), allow_redirects=True)
    assert r.status_code == 200
    assert r.request.method == "HEAD"
    assert r.history[0].status_code == 303
    assert r.history[0].is_redirect


def test_fragment_maintained_on_redirect(httpbin_url):
    fragment = "#view=edit&token=hunter2"
    r = requests.get(httpbin_url("redirect-to?url=get") + fragment)

    assert len(r.history) > 0
    assert r.history[0].request.url == httpbin_url("redirect-to?url=get") + fragment
    assert r.url == httpbin_url("get") + fragment


def test_requests_in_history_are_not_overridden(httpbin_url):
    resp = requests.get(httpbin_url("redirect/3"))
    urls = [r.url for r in resp.history]
    req_urls = [r.request.url for r in resp.history]
    assert urls == req_urls


def test_history_is_always_a_list(httpbin_url):
    """Show that even with redirects, Response.history is always a list."""
    resp = requests.get(httpbin_url("get"))
    assert isinstance(resp.history, list)
    resp = requests.get(httpbin_url("redirect/1"))
    assert isinstance(resp.history, list)
    assert not isinstance(resp.history, tuple)
