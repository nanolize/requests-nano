"""Tests of the one-shot request functions, taken over from tests/test_requests.py.

The headers that requests.get accepts and refuses.
"""

import pytest

import requests
from requests.compat import urljoin
from requests.exceptions import InvalidHeader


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


def test_header_validation(httpbin):
    """Ensure prepare_headers regex isn't flagging valid header contents."""
    valid_headers = {
        "foo": "bar baz qux",
        "bar": b"fbbq",
        "baz": "",
        "qux": "1",
    }
    r = requests.get(httpbin("get"), headers=valid_headers)
    for key in valid_headers.keys():
        assert valid_headers[key] == r.request.headers[key]


@pytest.mark.parametrize(
    "invalid_header, key",
    (
        ({"foo": 3}, "foo"),
        ({"bar": {"foo": "bar"}}, "bar"),
        ({"baz": ["foo", "bar"]}, "baz"),
    ),
)
def test_header_value_not_str(httpbin, invalid_header, key):
    """Ensure the header value is of type string or bytes as
    per discussion in GH issue #3386
    """
    with pytest.raises(InvalidHeader) as excinfo:
        requests.get(httpbin("get"), headers=invalid_header)
    assert key in str(excinfo.value)


@pytest.mark.parametrize(
    "invalid_header",
    (
        {"foo": "bar\r\nbaz: qux"},
        {"foo": "bar\n\rbaz: qux"},
        {"foo": "bar\nbaz: qux"},
        {"foo": "bar\rbaz: qux"},
        {"fo\ro": "bar"},
        {"fo\r\no": "bar"},
        {"fo\n\ro": "bar"},
        {"fo\no": "bar"},
        {"foo": "bar\n"},
        {"foo\n": "bar"},
        {"foo": "bar\r\n"},
        {"foo": "\n"},
        {"foo": "\r\n"},
    ),
)
def test_header_no_return_chars(httpbin, invalid_header):
    """Ensure that a header containing return character sequences raise an
    exception. Otherwise, multiple headers are created from single string.
    """
    with pytest.raises(InvalidHeader):
        requests.get(httpbin("get"), headers=invalid_header)


@pytest.mark.parametrize(
    "invalid_header",
    (
        {" foo": "bar"},
        {"\tfoo": "bar"},
        {"    foo": "bar"},
        {"foo": " bar"},
        {"foo": "    bar"},
        {"foo": "\tbar"},
        {" ": "bar"},
    ),
)
def test_header_no_leading_space(httpbin, invalid_header):
    """Ensure headers containing leading whitespace raise
    InvalidHeader Error before sending.
    """
    with pytest.raises(InvalidHeader):
        requests.get(httpbin("get"), headers=invalid_header)


def test_header_with_subclass_types(httpbin):
    """If the subclasses does not behave *exactly* like
    the base bytes/str classes, this is not supported.
    This test is for backwards compatibility.
    """

    class MyString(str):
        pass

    class MyBytes(bytes):
        pass

    r_str = requests.get(httpbin("get"), headers={MyString("x-custom"): "myheader"})
    assert r_str.request.headers["x-custom"] == "myheader"

    r_bytes = requests.get(httpbin("get"), headers={MyBytes(b"x-custom"): b"myheader"})
    assert r_bytes.request.headers["x-custom"] == b"myheader"

    r_mixed = requests.get(
        httpbin("get"), headers={MyString("x-custom"): MyBytes(b"myheader")}
    )
    assert r_mixed.request.headers["x-custom"] == b"myheader"
