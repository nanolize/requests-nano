"""Request and PreparedRequest: building and preparing a request."""

import io

import pytest

import requests
from requests.exceptions import (
    InvalidHeader,
    InvalidJSONError,
    InvalidURL,
    MissingSchema,
)
from requests.models import PreparedRequest


def prepared(*args, **kwargs):
    return requests.Request(*args, **kwargs).prepare()


def test_request_defaults_and_repr():
    req = requests.Request()
    assert repr(req) == "<Request [None]>"
    assert req.method is None
    assert req.url is None
    assert req.headers == {}
    assert req.files == []
    assert req.data == []
    assert req.params == {}
    assert req.json is None
    assert req.auth is None
    assert req.cookies is None
    assert req.hooks == {"response": []}
    assert repr(requests.Request("GET", "http://example.com")) == "<Request [GET]>"


def test_request_registers_hooks_and_rejects_unknown_event():
    def first(response, **kwargs):
        return response

    def second(response, **kwargs):
        return response

    req = requests.Request("GET", "http://example.com", hooks={"response": first})
    assert req.hooks == {"response": [first]}
    req = requests.Request(
        "GET", "http://example.com", hooks={"response": [first, 3, second]}
    )
    assert req.hooks == {"response": [first, second]}
    with pytest.raises(ValueError) as error:
        requests.Request("GET", "http://example.com", hooks={"bogus": first})
    assert str(error.value) == 'Unsupported event specified, with event name "bogus"'


def test_unprepared_prepared_request():
    p = PreparedRequest()
    assert repr(p) == "<PreparedRequest [None]>"
    assert p.method is None
    assert p.url is None
    assert p.headers is None
    assert p.body is None
    assert p.hooks == {"response": []}
    assert requests.PreparedRequest().body is None


def test_request_prepare_returns_prepared_request():
    p = prepared("get", "http://example.com/a", headers={"X-Test": "1"})
    assert isinstance(p, requests.PreparedRequest)
    assert isinstance(p, PreparedRequest)
    assert repr(p) == "<PreparedRequest [GET]>"
    assert p.method == "GET"
    assert p.url == "http://example.com/a"
    assert dict(p.headers) == {"X-Test": "1"}
    assert p.headers["x-test"] == "1"
    assert p.body is None
    assert p.hooks == {"response": []}


def test_prepare_method_uppercases_and_keeps_none():
    p = PreparedRequest()
    assert p.prepare_method("pAtCh") is None
    assert p.method == "PATCH"
    p.prepare_method(None)
    assert p.method is None


@pytest.mark.parametrize(
    "url, params, expected",
    (
        ("http://example.com", None, "http://example.com/"),
        ("http://example.com", {}, "http://example.com/"),
        ("http://example.com/p", {"a": "1"}, "http://example.com/p?a=1"),
        ("http://example.com/p", [("b", "2"), ("a", "1")], "http://example.com/p?b=2&a=1"),
        ("http://example.com/p", "a=1&b=2", "http://example.com/p?a=1&b=2"),
        (
            "http://example.com/a b?x=1",
            {"k": ["v1", "v2"], "n": None, "u": "é"},
            "http://example.com/a%20b?x=1&k=v1&k=v2&u=%C3%A9",
        ),
        (b"http://example.com/p", None, "http://example.com/p"),
        ("HTTP://EXAMPLE.com:80/p", None, "http://example.com:80/p"),
        ("http://bücher.example/", None, "http://xn--bcher-kva.example/"),
        ("mailto:user@example.com", {"a": "b"}, "mailto:user@example.com"),
    ),
)
def test_prepare_url(url, params, expected):
    p = PreparedRequest()
    assert p.prepare_url(url, params) is None
    assert p.url == expected


@pytest.mark.parametrize(
    "url, exception, message",
    (
        (
            "example.com/path",
            MissingSchema,
            "Invalid URL 'example.com/path': No scheme supplied. "
            "Perhaps you meant https://example.com/path?",
        ),
        ("http://", InvalidURL, "Invalid URL 'http://': No host supplied"),
        ("http://*.example.com", InvalidURL, "URL has an invalid label."),
        ("http://.example.com", InvalidURL, "URL has an invalid label."),
    ),
)
def test_prepare_url_rejects(url, exception, message):
    p = PreparedRequest()
    with pytest.raises(exception) as error:
        p.prepare_url(url, None)
    assert str(error.value) == message
    assert p.url is None


def test_prepare_headers():
    p = PreparedRequest()
    assert p.prepare_headers(None) is None
    assert dict(p.headers) == {}
    p.prepare_headers({"Accept": "a/b", b"X-Bytes": b"v"})
    assert dict(p.headers) == {"Accept": "a/b", "X-Bytes": b"v"}
    assert p.headers["accept"] == "a/b"
    # a second call replaces the headers of the first
    p.prepare_headers({"Other": "1"})
    assert dict(p.headers) == {"Other": "1"}


@pytest.mark.parametrize("headers", ({"X": "a\nb"}, {"X": 1}, {"X": " lead"}))
def test_prepare_headers_rejects_invalid_value(headers):
    p = PreparedRequest()
    with pytest.raises(InvalidHeader):
        p.prepare_headers(headers)


def test_prepare_body_json():
    p = prepared("POST", "http://example.com", json={"a": 1, "b": [1, 2]})
    assert p.body == b'{"a": 1, "b": [1, 2]}'
    assert dict(p.headers) == {
        "Content-Length": "21",
        "Content-Type": "application/json",
    }
    assert prepared("POST", "http://example.com", json={}).body == b"{}"
    assert prepared("POST", "http://example.com", json=0).body == b"0"
    assert prepared("POST", "http://example.com", json="é").body == b'"\\u00e9"'
    custom = prepared(
        "POST", "http://example.com", json=[], headers={"content-type": "x/y"}
    )
    assert custom.body == b"[]"
    assert custom.headers["Content-Type"] == "x/y"


def test_prepare_body_json_rejects_nan():
    with pytest.raises(InvalidJSONError) as error:
        prepared("POST", "http://example.com", json=float("nan"))
    assert str(error.value) == "Out of range float values are not JSON compliant"


def test_prepare_body_form_and_raw_data():
    form = prepared("POST", "http://example.com", data={"a": "1", "b": ["x", "y"]})
    assert form.body == "a=1&b=x&b=y"
    assert dict(form.headers) == {
        "Content-Length": "11",
        "Content-Type": "application/x-www-form-urlencoded",
    }
    pairs = prepared("POST", "http://example.com", data=[("b", "2"), ("a", "1 &")])
    assert pairs.body == "b=2&a=1+%26"
    raw = prepared("POST", "http://example.com", data="raw")
    assert raw.body == "raw"
    assert dict(raw.headers) == {"Content-Length": "3"}
    text = prepared("POST", "http://example.com", data="é")
    assert text.headers["Content-Length"] == "2"


def test_prepare_body_directly_on_prepared_request():
    p = PreparedRequest()
    p.prepare_method("POST")
    p.prepare_headers({})
    assert p.prepare_body({"k": "v"}, None) is None
    assert p.body == "k=v"
    assert p.headers["Content-Length"] == "3"
    p.prepare_body(None, None, {"j": True})
    assert p.body == b'{"j": true}'
    assert p.headers["Content-Length"] == "11"
    # the content type of the first call stays
    assert p.headers["Content-Type"] == "application/x-www-form-urlencoded"


def test_prepare_body_stream():
    stream = io.BytesIO(b"test data")
    p = prepared("POST", "http://example.com", data=stream)
    assert p.body.read() == b"test data"
    assert dict(p.headers) == {"Content-Length": "9"}
    chunked = prepared("POST", "http://example.com", data=iter([b"a", b"b"]))
    assert dict(chunked.headers) == {"Transfer-Encoding": "chunked"}
    assert list(chunked.body) == [b"a", b"b"]


def test_prepare_body_files():
    p = prepared(
        "POST",
        "http://example.com",
        data={"k": "v"},
        files={"f": ("name.txt", b"content", "text/plain", {"X-A": "1"})},
    )
    content_type = p.headers["Content-Type"]
    prefix = "multipart/form-data; boundary="
    assert content_type.startswith(prefix)
    boundary = content_type[len(prefix) :].encode("ascii")
    assert len(boundary) > 0
    assert p.body == (
        b"--" + boundary + b"\r\n"
        b'Content-Disposition: form-data; name="k"\r\n\r\nv\r\n'
        b"--" + boundary + b"\r\n"
        b'Content-Disposition: form-data; name="f"; filename="name.txt"\r\n'
        b"Content-Type: text/plain\r\nX-A: 1\r\n\r\ncontent\r\n"
        b"--" + boundary + b"--\r\n"
    )
    assert p.headers["Content-Length"] == str(len(p.body))

    named = prepared("POST", "http://example.com", files=[("f", io.BytesIO(b"abc"))])
    boundary = named.headers["Content-Type"][len(prefix) :].encode("ascii")
    assert named.body == (
        b"--" + boundary + b"\r\n"
        b'Content-Disposition: form-data; name="f"; filename="f"\r\n\r\nabc\r\n'
        b"--" + boundary + b"--\r\n"
    )


def test_prepare_body_rejects_string_data_with_files_and_stream_with_files():
    with pytest.raises(ValueError) as error:
        prepared("POST", "http://example.com", data="x", files={"f": "c"})
    assert str(error.value) == "Data must not be a string."
    with pytest.raises(NotImplementedError) as error:
        prepared("POST", "http://example.com", data=io.BytesIO(b"x"), files={"f": "c"})
    assert str(error.value) == "Streamed bodies and files are mutually exclusive."


def test_prepare_content_length():
    p = PreparedRequest()
    p.prepare_method("GET")
    p.prepare_headers(None)
    assert p.prepare_content_length(None) is None
    assert dict(p.headers) == {}
    p.prepare_content_length(b"abcd")
    assert dict(p.headers) == {"Content-Length": "4"}
    # an empty body sets nothing and leaves what is there
    p.prepare_content_length(b"")
    assert dict(p.headers) == {"Content-Length": "4"}

    post = PreparedRequest()
    post.prepare_method("POST")
    post.prepare_headers(None)
    post.prepare_content_length(None)
    assert dict(post.headers) == {"Content-Length": "0"}
    post.prepare_content_length(io.BytesIO(b"123456"))
    assert dict(post.headers) == {"Content-Length": "6"}


def test_prepare_auth():
    p = prepared("GET", "http://example.com/", auth=("user", "pass"))
    assert dict(p.headers) == {"Authorization": "Basic dXNlcjpwYXNz"}

    from_url = prepared("GET", "http://u:p%40@example.com/")
    assert from_url.url == "http://u:p%40@example.com/"
    assert dict(from_url.headers) == {"Authorization": "Basic dTpwQA=="}

    seen = []

    def token_auth(request):
        seen.append(request.url)
        request.headers["Authorization"] = "Token abc"
        return request

    explicit = prepared("POST", "http://u:p@example.com/", auth=token_auth)
    assert seen == ["http://u:p@example.com/"]
    assert dict(explicit.headers) == {
        "Content-Length": "0",
        "Authorization": "Token abc",
    }

    none = PreparedRequest()
    none.prepare_method("GET")
    none.prepare_url("http://example.com/", None)
    none.prepare_headers(None)
    assert none.prepare_auth(None) is None
    assert dict(none.headers) == {}
    none.prepare_auth(requests.auth.HTTPBasicAuth("a", "b"))
    assert dict(none.headers) == {"Authorization": "Basic YTpi"}


def test_prepare_cookies_only_first_call_sets_header():
    p = PreparedRequest()
    p.prepare_method("GET")
    p.prepare_url("http://example.com/", None)
    p.prepare_headers(None)
    assert p.prepare_cookies(None) is None
    assert dict(p.headers) == {}
    p.prepare_cookies({"a": "b", "c": "d"})
    assert dict(p.headers) == {"Cookie": "a=b; c=d"}
    # the header is not regenerated while it exists
    p.prepare_cookies({"e": "f"})
    assert dict(p.headers) == {"Cookie": "a=b; c=d"}
    del p.headers["Cookie"]
    p.prepare_cookies({"e": "f"})
    assert dict(p.headers) == {"Cookie": "e=f"}

    jar = requests.cookies.RequestsCookieJar()
    jar.set("k", "v", domain="example.com", path="/")
    jar.set("other", "x", domain="elsewhere.test", path="/")
    with_jar = prepared("GET", "http://example.com/", cookies=jar)
    assert dict(with_jar.headers) == {"Cookie": "k=v"}


def test_prepare_hooks():
    def first(response, **kwargs):
        return response

    def second(response, **kwargs):
        return response

    p = PreparedRequest()
    assert p.prepare_hooks(None) is None
    assert p.hooks == {"response": []}
    p.prepare_hooks({"response": first})
    p.prepare_hooks({"response": [second]})
    assert p.hooks == {"response": [first, second]}
    with pytest.raises(ValueError) as error:
        p.prepare_hooks({"request": first})
    assert str(error.value) == 'Unsupported event specified, with event name "request"'

    through_request = prepared("GET", "http://example.com", hooks={"response": first})
    assert through_request.hooks == {"response": [first]}


def test_prepare_with_all_parts():
    p = PreparedRequest()
    assert (
        p.prepare(
            method="post",
            url="http://example.com/p",
            headers={"X-A": "1"},
            data={"k": "v"},
            params={"q": "1"},
            auth=("user", "pass"),
            cookies={"c": "d"},
        )
        is None
    )
    assert p.method == "POST"
    assert p.url == "http://example.com/p?q=1"
    assert p.body == "k=v"
    assert dict(p.headers) == {
        "X-A": "1",
        "Cookie": "c=d",
        "Content-Length": "3",
        "Content-Type": "application/x-www-form-urlencoded",
        "Authorization": "Basic dXNlcjpwYXNz",
    }


def test_copy_is_independent_in_headers():
    p = prepared(
        "POST", "http://example.com/p", data="body", headers={"X-A": "1"}
    )
    c = p.copy()
    assert isinstance(c, PreparedRequest)
    assert repr(c) == "<PreparedRequest [POST]>"
    assert c.method == "POST"
    assert c.url == "http://example.com/p"
    assert c.body == "body"
    assert dict(c.headers) == {"X-A": "1", "Content-Length": "4"}
    c.headers["X-B"] = "2"
    c.method = "PUT"
    c.url = "http://example.com/other"
    assert dict(p.headers) == {"X-A": "1", "Content-Length": "4"}
    assert p.method == "POST"
    assert p.url == "http://example.com/p"

    empty = PreparedRequest().copy()
    assert empty.headers is None
    assert empty.method is None
    assert empty.body is None
