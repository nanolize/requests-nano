"""The URL, proxy, cookie and mapping names requests keeps for older callers."""

import collections.abc
import os

import pytest

import requests
from requests.compat import (
    Morsel,
    MutableMapping,
    cookielib,
    getproxies,
    quote,
    urljoin,
    urlparse,
)
from requests.cookies import RequestsCookieJar, morsel_to_cookie
from requests.models import urlencode
from requests.structures import CaseInsensitiveDict
from requests.utils import add_dict_to_cookiejar


@pytest.mark.parametrize(
    "args, kwargs, expected",
    (
        (("",), {}, ""),
        (("abc",), {}, "abc"),
        (("a b",), {}, "a%20b"),
        (("/path/to",), {}, "/path/to"),
        (("/path/to",), {"safe": ""}, "%2Fpath%2Fto"),
        (("a&b=c",), {}, "a%26b%3Dc"),
        (("a&b=c",), {"safe": "&="}, "a&b=c"),
        (("é",), {}, "%C3%A9"),
        (("é",), {"encoding": "latin-1"}, "%E9"),
        ((b"\xff\x00",), {}, "%FF%00"),
        (("A-Za-z0-9_.~",), {}, "A-Za-z0-9_.~"),
    ),
)
def test_quote(args, kwargs, expected):
    assert quote(*args, **kwargs) == expected


@pytest.mark.parametrize(
    "base, url, expected",
    (
        ("http://a/b/c/d", "e", "http://a/b/c/e"),
        ("http://a/b/c/d", "/e", "http://a/e"),
        ("http://a/b/c/d", "../e", "http://a/b/e"),
        ("http://a/b/c/d", "//other/e", "http://other/e"),
        ("http://a/b/c/d", "https://x/y", "https://x/y"),
        ("http://a/b/c/d", "?q=1", "http://a/b/c/d?q=1"),
        ("http://a/b/c/d", "", "http://a/b/c/d"),
        ("", "e", "e"),
        ("http://a/", "get", "http://a/get"),
        (b"http://a/b", b"c", b"http://a/c"),
    ),
)
def test_urljoin(base, url, expected):
    assert urljoin(base, url) == expected


def test_urlparse_splits_a_full_url():
    parsed = urlparse("http://user:pw@Example.com:8080/a/b;params?q=1&r=2#frag")
    assert tuple(parsed) == (
        "http",
        "user:pw@Example.com:8080",
        "/a/b",
        "params",
        "q=1&r=2",
        "frag",
    )
    assert parsed.scheme == "http"
    assert parsed.netloc == "user:pw@Example.com:8080"
    assert parsed.path == "/a/b"
    assert parsed.params == "params"
    assert parsed.query == "q=1&r=2"
    assert parsed.fragment == "frag"
    assert parsed.username == "user"
    assert parsed.password == "pw"
    assert parsed.hostname == "example.com"
    assert parsed.port == 8080
    assert parsed.geturl() == "http://user:pw@Example.com:8080/a/b;params?q=1&r=2#frag"


@pytest.mark.parametrize(
    "url, expected",
    (
        ("", ("", "", "", "", "", "")),
        ("example.com/path", ("", "", "example.com/path", "", "", "")),
        ("//example.com/path", ("", "example.com", "/path", "", "", "")),
        ("mailto:user@example.com", ("mailto", "", "user@example.com", "", "", "")),
        ("HTTPS://h", ("https", "h", "", "", "", "")),
        (b"http://h/p?q", (b"http", b"h", b"/p", b"", b"q", b"")),
    ),
)
def test_urlparse_parts(url, expected):
    assert tuple(urlparse(url)) == expected


def test_urlparse_without_host_or_port():
    parsed = urlparse("/only/a/path")
    assert parsed.hostname is None
    assert parsed.port is None
    assert parsed.username is None
    assert parsed.password is None


@pytest.mark.parametrize(
    "query, kwargs, expected",
    (
        ({}, {}, ""),
        ([], {}, ""),
        ({"a": "1"}, {}, "a=1"),
        ([("a", "1"), ("b", "x y")], {}, "a=1&b=x+y"),
        ([("k", "é"), ("&", "=")], {}, "k=%C3%A9&%26=%3D"),
        ([("a", b"\xff")], {}, "a=%FF"),
        ([("a", 1), ("b", None)], {}, "a=1&b=None"),
        ([("a", ["1", "2"])], {"doseq": True}, "a=1&a=2"),
        ([("a", [])], {"doseq": True}, ""),
        ([("a", ["1", "2"])], {}, "a=%5B%271%27%2C+%272%27%5D"),
    ),
)
def test_urlencode(query, kwargs, expected):
    assert urlencode(query, **kwargs) == expected


def test_urlencode_rejects_what_is_no_mapping_or_pair_sequence():
    with pytest.raises(TypeError):
        urlencode("abc")


def test_prepared_url_carries_the_urlencoded_params():
    params = [("a", "1"), ("b", "x y"), ("k", "é")]
    prepared = requests.Request("get", "http://example.com/p", params=params).prepare()
    assert prepared.method == "GET"
    assert prepared.url == "http://example.com/p?" + urlencode(params)
    assert prepared.url == "http://example.com/p?a=1&b=x+y&k=%C3%A9"
    assert urlparse(prepared.url).query == "a=1&b=x+y&k=%C3%A9"


def test_getproxies_reads_the_proxy_environment(monkeypatch):
    for name in list(os.environ):
        if name.lower().endswith("_proxy"):
            monkeypatch.delenv(name)
    monkeypatch.delenv("REQUEST_METHOD", raising=False)
    monkeypatch.setenv("http_proxy", "http://proxy.example:3128")
    monkeypatch.setenv("https_proxy", "http://secure.example:3129")
    monkeypatch.setenv("no_proxy", "localhost,.internal")
    assert getproxies() == {
        "http": "http://proxy.example:3128",
        "https": "http://secure.example:3129",
        "no": "localhost,.internal",
    }

    # A second call sees the environment as it is then.
    monkeypatch.delenv("https_proxy")
    monkeypatch.delenv("no_proxy")
    monkeypatch.setenv("ALL_PROXY", "socks5://all.example:1080")
    assert getproxies() == {
        "http": "http://proxy.example:3128",
        "all": "socks5://all.example:1080",
    }


def test_mutable_mapping_is_the_abstract_base_class():
    assert MutableMapping == collections.abc.MutableMapping
    assert issubclass(CaseInsensitiveDict, MutableMapping)
    assert issubclass(RequestsCookieJar, MutableMapping)
    assert isinstance({}, MutableMapping)
    assert isinstance(CaseInsensitiveDict(), MutableMapping)
    assert not isinstance((), MutableMapping)
    assert not isinstance(frozenset(), MutableMapping)


def test_mutable_mapping_gives_a_subclass_its_mixin_methods():
    class Store(MutableMapping):
        def __init__(self):
            self.data = {}

        def __getitem__(self, key):
            return self.data[key]

        def __setitem__(self, key, value):
            self.data[key] = value

        def __delitem__(self, key):
            del self.data[key]

        def __iter__(self):
            return iter(self.data)

        def __len__(self):
            return len(self.data)

    store = Store()
    store.update({"a": 1}, b=2)
    assert store.setdefault("c", 3) == 3
    assert sorted(store.items()) == [("a", 1), ("b", 2), ("c", 3)]
    assert store.pop("a") == 1
    assert store.get("a") is None
    assert "b" in store
    assert len(store) == 2
    store.clear()
    assert len(store) == 0


def test_cookielib_is_the_cookie_jar_module():
    assert issubclass(RequestsCookieJar, cookielib.CookieJar)
    jar = cookielib.CookieJar()
    assert len(jar) == 0
    returned = add_dict_to_cookiejar(jar, {"a": "1", "b": "2"})
    assert isinstance(returned, cookielib.CookieJar)
    assert sorted((cookie.name, cookie.value) for cookie in jar) == [
        ("a", "1"),
        ("b", "2"),
    ]
    assert all(isinstance(cookie, cookielib.Cookie) for cookie in jar)
    jar.clear()
    assert len(jar) == 0


def test_morsel_holds_a_cookie_and_becomes_a_cookielib_cookie():
    morsel = Morsel()
    assert morsel.key is None
    assert morsel.value is None
    morsel.set("name", "value", "coded")
    morsel["path"] = "/p"
    morsel["domain"] = "example.org"
    morsel["secure"] = True
    assert morsel.key == "name"
    assert morsel.value == "value"
    assert morsel.coded_value == "coded"
    assert morsel["path"] == "/p"
    assert morsel["max-age"] == ""
    assert morsel.OutputString() == "name=coded; Domain=example.org; Path=/p; Secure"

    cookie = morsel_to_cookie(morsel)
    assert isinstance(cookie, cookielib.Cookie)
    assert cookie.name == "name"
    assert cookie.value == "value"
    assert cookie.path == "/p"
    assert cookie.domain == "example.org"
    assert cookie.secure is True
    assert cookie.expires is None


@pytest.mark.parametrize("host", ("example.org", b"example.org"))
def test_cookies_are_chosen_by_the_host_header(host):
    jar = RequestsCookieJar()
    jar.set("mine", "1", domain="example.org", path="/")
    jar.set("other", "2", domain="elsewhere.test", path="/")
    assert isinstance(jar, cookielib.CookieJar)

    request = requests.Request(
        "GET", "http://127.0.0.1/path", headers={"Host": host}, cookies=jar
    )
    prepared = request.prepare()
    # The Host header, text or bytes, names the host the cookies are chosen for.
    assert prepared.headers["Cookie"] == "mine=1"

    plain = requests.Request("GET", "http://127.0.0.1/path", cookies=jar).prepare()
    assert "Cookie" not in plain.headers
