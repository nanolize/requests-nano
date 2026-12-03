"""``cookiejar_from_dict`` and ``morsel_to_cookie``."""

import time

import pytest

from requests.compat import Morsel, cookielib
from requests.cookies import RequestsCookieJar, cookiejar_from_dict, morsel_to_cookie


def names_and_values(jar):
    return [(cookie.name, cookie.value) for cookie in jar]


def test_cookiejar_from_dict_without_a_dictionary_gives_an_empty_jar():
    jar = cookiejar_from_dict(None)
    assert isinstance(jar, RequestsCookieJar)
    assert len(jar) == 0
    jar = cookiejar_from_dict({})
    assert isinstance(jar, RequestsCookieJar)
    assert jar.items() == []


def test_cookiejar_from_dict_makes_a_cookie_of_each_item():
    jar = cookiejar_from_dict({"a": "1", "b": "2"})
    assert isinstance(jar, RequestsCookieJar)
    assert jar.items() == [("a", "1"), ("b", "2")]
    cookies = list(jar)
    assert [cookie.domain for cookie in cookies] == ["", ""]
    assert [cookie.path for cookie in cookies] == ["/", "/"]
    assert [cookie.secure for cookie in cookies] == [False, False]
    assert [cookie.expires for cookie in cookies] == [None, None]
    assert [cookie.discard for cookie in cookies] == [True, True]


def test_cookiejar_from_dict_adds_to_a_given_jar_and_overwrites():
    jar = RequestsCookieJar()
    jar.set("a", "old")
    jar.set("keep", "k")
    result = cookiejar_from_dict({"a": "new", "b": "2"}, jar)
    assert result.items() == [("a", "new"), ("keep", "k"), ("b", "2")]
    assert jar.items() == [("a", "new"), ("keep", "k"), ("b", "2")]


def test_cookiejar_from_dict_without_overwrite_keeps_names_of_the_jar():
    jar = RequestsCookieJar()
    jar.set("a", "old")
    result = cookiejar_from_dict({"a": "new", "b": "2"}, jar, overwrite=False)
    assert result.items() == [("a", "old"), ("b", "2")]
    assert jar.items() == [("a", "old"), ("b", "2")]
    # a name the jar has in another domain is kept as well, and not added
    other = RequestsCookieJar()
    other.set("a", "old", domain="x.com")
    cookiejar_from_dict({"a": "new"}, cookiejar=other, overwrite=False)
    assert other.items() == [("a", "old")]
    cookiejar_from_dict({"a": "new"}, cookiejar=other, overwrite=True)
    assert other.items() == [("a", "old"), ("a", "new")]


def test_cookiejar_from_dict_with_none_leaves_a_given_jar_as_it_is():
    jar = RequestsCookieJar()
    jar.set("a", "1")
    result = cookiejar_from_dict(None, jar)
    assert result.items() == [("a", "1")]
    assert jar.items() == [("a", "1")]


def test_cookiejar_from_dict_fills_a_plain_cookie_jar():
    plain = cookielib.CookieJar()
    result = cookiejar_from_dict({"a": "1"}, plain)
    assert isinstance(result, cookielib.CookieJar)
    assert not isinstance(result, RequestsCookieJar)
    assert names_and_values(result) == [("a", "1")]
    assert names_and_values(plain) == [("a", "1")]
    cookiejar_from_dict({"a": "2", "b": "3"}, plain, overwrite=False)
    assert names_and_values(plain) == [("a", "1"), ("b", "3")]
    cookiejar_from_dict({"a": "2", "b": "4"}, plain)
    assert names_and_values(plain) == [("a", "2"), ("b", "4")]


def test_cookiejar_from_dict_drops_escaped_quotes_from_a_quoted_value():
    jar = cookiejar_from_dict({"quoted": '"x\\"y"', "bare": 'x\\"y'})
    assert jar["quoted"] == '"xy"'
    assert jar["bare"] == 'x\\"y'


def test_morsel_to_cookie_copies_the_fields_of_the_morsel():
    morsel = Morsel()
    morsel.set("key", "value", "value")
    morsel["domain"] = ".x.com"
    morsel["path"] = "/p"
    morsel["comment"] = "hi"
    morsel["secure"] = True
    morsel["httponly"] = True
    morsel["version"] = 1
    cookie = morsel_to_cookie(morsel)
    assert isinstance(cookie, cookielib.Cookie)
    assert cookie.name == "key"
    assert cookie.value == "value"
    assert cookie.domain == ".x.com"
    assert cookie.domain_specified is True
    assert cookie.domain_initial_dot is True
    assert cookie.path == "/p"
    assert cookie.path_specified is True
    assert cookie.comment == "hi"
    assert cookie.comment_url is True
    assert cookie.secure is True
    assert cookie.get_nonstandard_attr("HttpOnly") is True
    assert cookie.version == 1
    assert cookie.expires is None
    assert cookie.discard is False
    assert cookie.port is None
    assert cookie.port_specified is False
    assert cookie.rfc2109 is False


def test_morsel_to_cookie_of_a_morsel_with_a_name_and_value_only():
    morsel = Morsel()
    morsel.set("key", "value", "value")
    cookie = morsel_to_cookie(morsel)
    assert cookie.name == "key"
    assert cookie.value == "value"
    assert cookie.domain == ""
    assert cookie.domain_specified is False
    assert cookie.domain_initial_dot is False
    assert cookie.path == ""
    assert cookie.path_specified is False
    assert cookie.comment == ""
    assert cookie.comment_url is False
    assert cookie.secure is False
    assert cookie.has_nonstandard_attr("HttpOnly") is True
    assert cookie.get_nonstandard_attr("HttpOnly") == ""
    assert cookie.version == 0
    assert cookie.expires is None
    assert cookie.discard is False


@pytest.mark.parametrize(
    "text, seconds",
    (
        ("Thu, 01-Jan-1970 00:00:00 GMT", 0),
        ("Thu, 01-Jan-1970 00:01:00 GMT", 60),
        ("Wed, 09-Jun-2021 10:18:14 GMT", 1623233894),
    ),
)
def test_morsel_to_cookie_reads_expires_as_gmt(text, seconds):
    morsel = Morsel()
    morsel.set("key", "value", "value")
    morsel["expires"] = text
    cookie = morsel_to_cookie(morsel)
    assert cookie.expires == seconds


@pytest.mark.parametrize(
    "text",
    (
        "Thu, 01 Jan 1970 00:00:01 GMT",
        "Thu, 01-Jan-1970 00:00:01",
        "1970-01-01T00:00:01Z",
    ),
)
def test_morsel_to_cookie_rejects_expires_in_another_format(text):
    morsel = Morsel()
    morsel.set("key", "value", "value")
    morsel["expires"] = text
    with pytest.raises(ValueError):
        morsel_to_cookie(morsel)


@pytest.mark.parametrize("max_age", (60, "60", "0", "-5"))
def test_morsel_to_cookie_counts_max_age_from_now(max_age):
    morsel = Morsel()
    morsel.set("key", "value", "value")
    morsel["max-age"] = max_age
    before = time.time()
    cookie = morsel_to_cookie(morsel)
    after = time.time()
    assert isinstance(cookie.expires, int)
    assert int(before + int(max_age)) <= cookie.expires
    assert cookie.expires <= int(after + int(max_age))


def test_morsel_to_cookie_prefers_max_age_to_expires():
    morsel = Morsel()
    morsel.set("key", "value", "value")
    morsel["expires"] = "Thu, 01-Jan-1970 00:01:00 GMT"
    assert morsel_to_cookie(morsel).expires == 60
    morsel["max-age"] = "3600"
    before = time.time()
    cookie = morsel_to_cookie(morsel)
    assert cookie.expires >= int(before + 3600)
    # a max-age that is not set, or zero as a number, leaves expires to decide
    morsel["max-age"] = 0
    assert morsel_to_cookie(morsel).expires == 60
    morsel["max-age"] = ""
    assert morsel_to_cookie(morsel).expires == 60


@pytest.mark.parametrize("max_age", ("woops", "1.5", "1h"))
def test_morsel_to_cookie_rejects_max_age_that_is_no_integer(max_age):
    morsel = Morsel()
    morsel.set("key", "value", "value")
    morsel["max-age"] = max_age
    with pytest.raises(TypeError, match="max-age: .* must be integer"):
        morsel_to_cookie(morsel)
