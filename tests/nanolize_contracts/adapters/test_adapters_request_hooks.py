"""proxy_headers, request_url, add_headers and build_response of HTTPAdapter."""

import io

import pytest
import urllib3

import requests
from requests.adapters import HTTPAdapter


def prepared(url, method="GET", **kwargs):
    return requests.Request(method, url, **kwargs).prepare()


def raw_response(body=b"hello", headers=None, status=200, reason="OK"):
    return urllib3.HTTPResponse(
        body=io.BytesIO(body),
        headers=headers or {},
        status=status,
        reason=reason,
        preload_content=False,
    )


@pytest.mark.parametrize(
    "proxy, expected",
    [
        ("http://user:pass@proxy.local", {"Proxy-Authorization": "Basic dXNlcjpwYXNz"}),
        (
            "http://user:pass@proxy.local:3128/",
            {"Proxy-Authorization": "Basic dXNlcjpwYXNz"},
        ),
        ("http://user:@proxy.local", {"Proxy-Authorization": "Basic dXNlcjo="}),
        (
            "http://us%20er:p%40ss@proxy.local:8080/",
            {"Proxy-Authorization": "Basic dXMgZXI6cEBzcw=="},
        ),
        ("https://u:p@proxy.local", {"Proxy-Authorization": "Basic dTpw"}),
    ],
)
def test_proxy_headers_carry_basic_credentials_of_the_proxy_url(proxy, expected):
    assert HTTPAdapter().proxy_headers(proxy) == expected


@pytest.mark.parametrize(
    "proxy",
    [
        "http://proxy.local",
        "http://proxy.local:3128/path",
        "http://user@proxy.local",
        "http://:pass@proxy.local",
        "",
    ],
)
def test_proxy_headers_are_empty_without_user_and_password(proxy):
    assert HTTPAdapter().proxy_headers(proxy) == {}


def test_proxy_headers_gives_a_fresh_dict_on_every_call():
    adapter = HTTPAdapter()
    first = adapter.proxy_headers("http://user:pass@proxy.local")
    first["X-Extra"] = "1"
    second = adapter.proxy_headers("http://user:pass@proxy.local")
    assert second == {"Proxy-Authorization": "Basic dXNlcjpwYXNz"}
    assert adapter.proxy_headers("http://proxy.local") == {}


@pytest.mark.parametrize(
    "url, proxies, expected",
    [
        ("http://example.com/a/b?x=1#frag", None, "/a/b?x=1"),
        ("http://example.com/a/b?x=1#frag", {}, "/a/b?x=1"),
        ("http://example.com", None, "/"),
        ("http://example.com?q=1", None, "/?q=1"),
        ("https://example.com/a/b?x=1", None, "/a/b?x=1"),
        ("http://127.0.0.1:10000//v:h", {}, "//v:h"),
        # a proxy for another scheme or another host does not apply
        ("http://example.com/x", {"https": "http://proxy.local:3128"}, "/x"),
        ("http://example.com/x", {"http://other.com": "http://proxy.local:3128"}, "/x"),
    ],
)
def test_request_url_is_the_path_when_no_proxy_applies(url, proxies, expected):
    assert HTTPAdapter().request_url(prepared(url), proxies) == expected


@pytest.mark.parametrize(
    "url, proxies, expected",
    [
        (
            "http://example.com/a/b?x=1#frag",
            {"http": "http://proxy.local:3128"},
            "http://example.com/a/b?x=1",
        ),
        (
            "http://u:p@example.com/a/b?x=1#frag",
            {"http": "http://proxy.local:3128"},
            "http://example.com/a/b?x=1",
        ),
        (
            "http://example.com",
            {"http": "http://proxy.local:3128"},
            "http://example.com/",
        ),
        (
            "http://example.com/x",
            {"all": "http://proxy.local:3128"},
            "http://example.com/x",
        ),
        (
            "http://example.com/x",
            {"http://example.com": "http://proxy.local:3128"},
            "http://example.com/x",
        ),
    ],
)
def test_request_url_is_the_full_url_through_an_http_proxy(url, proxies, expected):
    assert HTTPAdapter().request_url(prepared(url), proxies) == expected


@pytest.mark.parametrize(
    "url, proxies",
    [
        # HTTPS is tunnelled through the proxy: only the path is requested
        ("https://example.com/a/b?x=1#frag", {"https": "http://proxy.local:3128"}),
        ("https://example.com/a/b?x=1#frag", {"all": "http://proxy.local:3128"}),
        # SOCKS proxies relay the connection: only the path is requested
        ("http://example.com/a/b?x=1#frag", {"http": "socks5://proxy.local:1080"}),
        ("http://example.com/a/b?x=1#frag", {"http": "socks5h://proxy.local:1080"}),
        ("http://example.com/a/b?x=1#frag", {"http": "socks4a://proxy.local:1080"}),
        ("http://example.com/a/b?x=1#frag", {"http": "SOCKS5://proxy.local:1080"}),
    ],
)
def test_request_url_is_the_path_through_https_and_socks_proxies(url, proxies):
    assert HTTPAdapter().request_url(prepared(url), proxies) == "/a/b?x=1"


def test_add_headers_does_nothing_by_default():
    adapter = HTTPAdapter()
    request = prepared("http://example.com/x", headers={"X-One": "1"})
    before = dict(request.headers)
    result = adapter.add_headers(
        request,
        stream=True,
        timeout=3,
        verify=False,
        cert=None,
        proxies={"http": "http://u:p@proxy.local:3128"},
    )
    assert result is None
    assert dict(request.headers) == before == {"X-One": "1"}
    assert adapter.add_headers(request) is None
    assert dict(request.headers) == {"X-One": "1"}


def test_build_response_fills_the_response_from_the_transport_response():
    adapter = HTTPAdapter()
    request = prepared("http://example.com/p?q=1")
    raw = raw_response(
        body=b"caf\xe9",
        headers={"Content-Type": "text/html; charset=ISO-8859-1", "X-A": "1"},
        status=201,
        reason="Created",
    )
    response = adapter.build_response(request, raw)

    assert isinstance(response, requests.Response)
    assert response.status_code == 201
    assert response.reason == "Created"
    assert response.url == "http://example.com/p?q=1"
    assert response.encoding == "ISO-8859-1"
    assert response.ok is True
    assert response.history == []
    assert len(response.cookies) == 0
    assert response.request.url == "http://example.com/p?q=1"
    assert response.request.method == "GET"
    assert response.connection == adapter
    # the body is left unread on the transport response until it is asked for
    assert response.content == b"caf\xe9"
    assert response.text == "caf\xe9"


def test_build_response_headers_are_case_insensitive():
    response = HTTPAdapter().build_response(
        prepared("http://example.com/"),
        raw_response(headers={"Content-Type": "application/json", "X-Token": "abc"}),
    )
    assert response.headers["content-type"] == "application/json"
    assert response.headers["CONTENT-TYPE"] == "application/json"
    assert response.headers["x-token"] == "abc"
    assert dict(response.headers) == {
        "Content-Type": "application/json",
        "X-Token": "abc",
    }
    assert "missing" not in response.headers


@pytest.mark.parametrize(
    "headers, encoding",
    [
        ({}, None),
        ({"Content-Type": "image/png"}, None),
        ({"Content-Type": "text/plain"}, "ISO-8859-1"),
        ({"Content-Type": "application/json"}, "utf-8"),
        ({"content-type": "text/html; charset=UTF-16"}, "UTF-16"),
        ({"Content-Type": 'text/html; charset="koi8-r"'}, "koi8-r"),
    ],
)
def test_build_response_takes_the_encoding_from_the_content_type(headers, encoding):
    response = HTTPAdapter().build_response(
        prepared("http://example.com/"), raw_response(headers=headers)
    )
    assert response.encoding == encoding


@pytest.mark.parametrize(
    "status, reason, ok",
    [
        (200, "OK", True),
        (204, "No Content", True),
        (404, "Not Found", False),
        (503, None, False),
    ],
)
def test_build_response_status_and_reason(status, reason, ok):
    response = HTTPAdapter().build_response(
        prepared("http://example.com/missing", method="DELETE"),
        raw_response(body=b"", status=status, reason=reason),
    )
    assert response.status_code == status
    assert response.reason == reason
    assert response.ok is ok
    assert response.content == b""
    assert response.request.method == "DELETE"


def test_build_response_leaves_the_stream_readable_through_raw():
    response = HTTPAdapter().build_response(
        prepared("http://example.com/"), raw_response(body=b"abcdef")
    )
    assert response.raw.read(2) == b"ab"
    assert b"".join(response.iter_content(2)) == b"cdef"


def test_build_response_twice_gives_independent_responses():
    adapter = HTTPAdapter()
    request = prepared("http://example.com/")
    first = adapter.build_response(request, raw_response(body=b"one", status=200))
    second = adapter.build_response(
        request, raw_response(body=b"two", status=500, reason="Server Error")
    )
    assert (first.status_code, first.content) == (200, b"one")
    assert (second.status_code, second.content) == (500, b"two")
    assert first.reason == "OK"
    assert second.reason == "Server Error"
