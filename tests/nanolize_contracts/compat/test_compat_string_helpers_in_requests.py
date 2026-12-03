"""The internal string helpers as a user of requests meets them.

Methods, bytes parameters and header names of a prepared request come out as
native strings, non-ASCII hosts are IDNA encoded while ASCII hosts are kept,
and header names and values are checked for leading whitespace, reserved and
return characters.
"""

import pytest

import requests
from requests.exceptions import InvalidHeader, InvalidURL

URL = "http://example.com/"


@pytest.mark.parametrize(
    "method, expected",
    (
        ("get", "GET"),
        (b"get", "GET"),
        ("PoSt", "POST"),
        (b"PATCH", "PATCH"),
        ("", ""),
    ),
)
def test_prepared_method_is_upper_case_native_string(method, expected):
    prepared = requests.PreparedRequest()
    prepared.prepare_method(method)
    assert isinstance(prepared.method, str)
    assert prepared.method == expected


def test_bytes_params_are_appended_as_native_text():
    prepared = requests.PreparedRequest()
    prepared.prepare_url(URL, b"a=1&b=2")
    assert isinstance(prepared.url, str)
    assert prepared.url == "http://example.com/?a=1&b=2"

    prepared.prepare_url("http://example.com/?x=0", b"a=1")
    assert prepared.url == "http://example.com/?x=0&a=1"

    prepared.prepare_url(URL, "a=1&b=2")
    assert prepared.url == "http://example.com/?a=1&b=2"


def test_non_ascii_bytes_params_are_refused():
    prepared = requests.PreparedRequest()
    with pytest.raises(UnicodeDecodeError):
        prepared.prepare_url(URL, "a=é".encode())


@pytest.mark.parametrize(
    "url, expected",
    (
        ("http://example.com/", "http://example.com/"),
        ("http://xn--bcher-kva.example/", "http://xn--bcher-kva.example/"),
        ("http://bücher.example/", "http://xn--bcher-kva.example/"),
        ("http://bücher.example:8080/p?q=1", "http://xn--bcher-kva.example:8080/p?q=1"),
        ("http://ドメイン.テスト/", "http://xn--eckwd4c7c.xn--zckzah/"),
        ("http://user:pw@bücher.example/", "http://user:pw@xn--bcher-kva.example/"),
    ),
)
def test_only_non_ascii_hosts_are_idna_encoded(url, expected):
    prepared = requests.PreparedRequest()
    prepared.prepare_url(url, None)
    assert prepared.url == expected


@pytest.mark.parametrize(
    "url",
    (
        "http://*.example.com/",
        "http://*/",
        "http://.example.com/",
    ),
)
def test_hosts_with_an_invalid_label_are_refused(url):
    prepared = requests.PreparedRequest()
    with pytest.raises(InvalidURL) as excinfo:
        prepared.prepare_url(url, None)
    assert str(excinfo.value) == "URL has an invalid label."


def test_ascii_wildcard_inside_a_host_is_kept():
    # Only a leading "*" or "." makes an ASCII host invalid.
    prepared = requests.PreparedRequest()
    prepared.prepare_url("http://a*b.example.com/", None)
    assert prepared.url == "http://a*b.example.com/"


def test_header_names_become_native_strings():
    prepared = requests.PreparedRequest()
    prepared.prepare_headers({b"X-Bytes": "1", "X-Text": b"2"})
    names = list(prepared.headers)
    assert names == ["X-Bytes", "X-Text"]
    assert all(isinstance(name, str) for name in names)
    # Only the name is converted: the value stays what was given.
    assert prepared.headers["X-Bytes"] == "1"
    assert prepared.headers["x-text"] == b"2"


@pytest.mark.parametrize(
    "name, value",
    (
        ("X", ""),
        ("X", "v"),
        ("X Y", "a b"),
        ("X-Tab", "a\tb"),
        ("X-Colon", "a:b"),
        ("X-Trailing", "a "),
        (b"X", b""),
        (b"X-B", b"a b: c"),
    ),
)
def test_valid_header_parts_are_accepted(name, value):
    prepared = requests.PreparedRequest()
    prepared.prepare_headers({name: value})
    key = name if isinstance(name, str) else name.decode("ascii")
    assert list(prepared.headers.items()) == [(key, value)]


@pytest.mark.parametrize(
    "name",
    (
        "",
        " X",
        "\tX",
        ":X",
        "X:Y",
        "X:",
        "X\n",
        "X\rY",
        "X\r\nY",
        b"",
        b" X",
        b":X",
        b"X:Y",
        b"X\n",
        b"X\rY",
    ),
)
def test_invalid_header_names_are_refused(name):
    prepared = requests.PreparedRequest()
    with pytest.raises(InvalidHeader) as excinfo:
        prepared.prepare_headers({name: "value"})
    assert str(excinfo.value) == (
        "Invalid leading whitespace, reserved character(s), or return "
        f"character(s) in header name: {name!r}"
    )


@pytest.mark.parametrize(
    "value",
    (
        " v",
        "\tv",
        "\n",
        "v\n",
        "v\r",
        "a\r\nb",
        "\nv",
        b" v",
        b"\tv",
        b"v\n",
        b"a\rb",
    ),
)
def test_invalid_header_values_are_refused(value):
    prepared = requests.PreparedRequest()
    with pytest.raises(InvalidHeader) as excinfo:
        prepared.prepare_headers({"X-Test": value})
    assert str(excinfo.value) == (
        "Invalid leading whitespace, reserved character(s), or return "
        f"character(s) in header value: {value!r}"
    )


def test_headers_after_a_refused_header_start_afresh():
    prepared = requests.PreparedRequest()
    prepared.prepare_headers({"X-Old": "1"})
    assert list(prepared.headers.items()) == [("X-Old", "1")]

    with pytest.raises(InvalidHeader):
        prepared.prepare_headers({b"X-Good": "1", "X-Bad": " 2"})
    # The headers accepted before the refused one are kept, the old set is gone.
    assert list(prepared.headers.items()) == [("X-Good", "1")]

    prepared.prepare_headers({b"X-New": b"3"})
    assert list(prepared.headers.items()) == [("X-New", b"3")]

    prepared.prepare_headers(None)
    assert list(prepared.headers.items()) == []
