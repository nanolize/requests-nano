"""Original tests of tests/test_requests.py that build a Request or a Response
without any fixture, taken over as they are written there."""

import io

import pytest

import requests


def test_basic_building():
    req = requests.Request()
    req.url = "http://kennethreitz.org/"
    req.data = {"life": "42"}

    pr = req.prepare()
    assert pr.url == req.url
    assert pr.body == "life=42"


def test_path_is_not_double_encoded():
    request = requests.Request("GET", "http://0.0.0.0/get/test case").prepare()

    assert request.path_url == "/get/test%20case"


@pytest.mark.parametrize(
    "url, expected",
    (
        (
            "http://example.com/path#fragment",
            "http://example.com/path?a=b#fragment",
        ),
        (
            "http://example.com/path?key=value#fragment",
            "http://example.com/path?key=value&a=b#fragment",
        ),
    ),
)
def test_params_are_added_before_fragment(url, expected):
    request = requests.Request("GET", url, params={"a": "b"}).prepare()
    assert request.url == expected


def test_params_bytes_are_encoded():
    request = requests.Request(
        "GET", "http://example.com", params=b"test=foo"
    ).prepare()
    assert request.url == "http://example.com/?test=foo"


def test_binary_put():
    request = requests.Request(
        "PUT", "http://example.com", data="ööö".encode()
    ).prepare()
    assert isinstance(request.body, bytes)


def test_whitespaces_are_removed_from_url():
    # Test for issue #3696
    request = requests.Request("GET", " http://example.com").prepare()
    assert request.url == "http://example.com/"


def test_basicauth_encodes_byte_strings():
    """Ensure b'test' formats as the byte string "test" rather
    than the unicode string "b'test'" in Python 3.
    """
    auth = (b"\xc5\xafsername", b"test\xc6\xb6")
    r = requests.Request("GET", "http://localhost", auth=auth)
    p = r.prepare()

    assert p.headers["Authorization"] == "Basic xa9zZXJuYW1lOnRlc3TGtg=="


def test_links():
    r = requests.Response()
    r.headers = {
        "cache-control": "public, max-age=60, s-maxage=60",
        "connection": "keep-alive",
        "content-encoding": "gzip",
        "content-type": "application/json; charset=utf-8",
        "date": "Sat, 26 Jan 2013 16:47:56 GMT",
        "etag": '"6ff6a73c0e446c1f61614769e3ceb778"',
        "last-modified": "Sat, 26 Jan 2013 16:22:39 GMT",
        "link": (
            "<https://api.github.com/users/kennethreitz/repos?"
            'page=2&per_page=10>; rel="next", <https://api.github.'
            "com/users/kennethreitz/repos?page=7&per_page=10>; "
            ' rel="last"'
        ),
        "server": "GitHub.com",
        "status": "200 OK",
        "vary": "Accept",
        "x-content-type-options": "nosniff",
        "x-github-media-type": "github.beta",
        "x-ratelimit-limit": "60",
        "x-ratelimit-remaining": "57",
    }
    assert r.links["next"]["rel"] == "next"


def test_empty_response_has_content_none():
    r = requests.Response()
    assert r.content is None


def test_response_reason_unicode():
    # check for unicode HTTP status
    r = requests.Response()
    r.url = "unicode URL"
    r.reason = "Komponenttia ei löydy".encode()
    r.status_code = 404
    r.encoding = None
    assert not r.ok  # old behaviour - crashes here


def test_response_reason_unicode_fallback():
    # check raise_status falls back to ISO-8859-1
    r = requests.Response()
    r.url = "some url"
    reason = "Komponenttia ei löydy"
    r.reason = reason.encode("latin-1")
    r.status_code = 500
    r.encoding = None
    with pytest.raises(requests.exceptions.HTTPError) as e:
        r.raise_for_status()
    assert reason in e.value.args[0]


def test_response_chunk_size_type():
    """Ensure that chunk_size is passed as None or an integer, otherwise
    raise a TypeError.
    """
    r = requests.Response()
    r.raw = io.BytesIO(b"the content")
    chunks = r.iter_content(1)
    assert all(len(chunk) == 1 for chunk in chunks)

    r = requests.Response()
    r.raw = io.BytesIO(b"the content")
    chunks = r.iter_content(None)
    assert list(chunks) == [b"the content"]

    r = requests.Response()
    r.raw = io.BytesIO(b"the content")
    with pytest.raises(TypeError):
        chunks = r.iter_content("1024")


def test_http_error():
    error = requests.exceptions.HTTPError()
    assert not error.response
    response = requests.Response()
    error = requests.exceptions.HTTPError(response=response)
    assert error.response == response
    error = requests.exceptions.HTTPError("message", response=response)
    assert str(error) == "message"
    assert error.response == response


def test_long_authinfo_in_url():
    url = "http://{}:{}@{}:9000/path?query#frag".format(
        "E8A3BE87-9E3F-4620-8858-95478E385B5B",
        "EA770032-DA4D-4D84-8CE9-29C6D910BF1E",
        "exactly-------------sixty-----------three------------characters",
    )
    r = requests.Request("GET", url).prepare()
    assert r.url == url


def test_nonhttp_schemes_dont_check_urls():
    test_urls = (
        "data:image/gif;base64,R0lGODlhAQABAHAAACH5BAUAAAAALAAAAAABAAEAAAICRAEAOw==",
        "file:///etc/passwd",
        "magnet:?xt=urn:btih:be08f00302bc2d1d3cfa3af02024fa647a271431",
    )
    for test_url in test_urls:
        req = requests.Request("GET", test_url)
        preq = req.prepare()
        assert test_url == preq.url


def test_response_without_release_conn():
    """Test `close` call for non-urllib3-like raw objects.
    Should work when `release_conn` attr doesn't exist on `response.raw`.
    """
    resp = requests.Response()
    resp.raw = io.StringIO("test")
    assert not resp.raw.closed
    resp.close()
    assert resp.raw.closed
