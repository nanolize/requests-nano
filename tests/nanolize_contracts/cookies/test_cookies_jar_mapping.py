"""The dictionary interface of ``RequestsCookieJar``."""

import pytest

from requests.compat import Morsel, MutableMapping, cookielib
from requests.cookies import CookieConflictError, RequestsCookieJar


def three_cookie_jar():
    jar = RequestsCookieJar()
    jar.set("a", "1", domain="b.com")
    jar.set("b", "2", domain="a.com")
    jar.set("c", "3", domain="b.com", path="/x")
    return jar


def test_new_jar_is_an_empty_cookie_jar_and_mapping():
    jar = RequestsCookieJar()
    assert isinstance(jar, cookielib.CookieJar)
    assert isinstance(jar, MutableMapping)
    assert len(jar) == 0
    assert jar.keys() == []
    assert jar.values() == []
    assert jar.items() == []
    assert list(jar) == []
    assert list(jar.iterkeys()) == []
    assert list(jar.itervalues()) == []
    assert list(jar.iteritems()) == []
    assert jar.get_dict() == {}
    assert "a" not in jar
    assert jar.get("a") is None
    assert jar.get("a", "fallback") == "fallback"


def test_set_returns_the_cookie_it_stored_with_default_attributes():
    jar = RequestsCookieJar()
    cookie = jar.set("name", "value")
    assert isinstance(cookie, cookielib.Cookie)
    assert cookie.name == "name"
    assert cookie.value == "value"
    assert cookie.domain == ""
    assert cookie.path == "/"
    assert cookie.secure is False
    assert cookie.expires is None
    assert cookie.discard is True
    assert cookie.version == 0
    assert cookie.port is None
    assert len(jar) == 1
    assert jar["name"] == "value"
    assert jar.get("name") == "value"
    assert jar.items() == [("name", "value")]


def test_set_passes_cookie_keywords_on_to_the_cookie():
    jar = RequestsCookieJar()
    cookie = jar.set(
        "a",
        "1",
        domain=".x.com",
        path="/p",
        secure=True,
        expires=10,
        discard=False,
        port="80",
        version=1,
        comment="c",
        rest={"HttpOnly": True, "SameSite": "Lax"},
    )
    assert cookie.domain == ".x.com"
    assert cookie.domain_specified is True
    assert cookie.domain_initial_dot is True
    assert cookie.path == "/p"
    assert cookie.path_specified is True
    assert cookie.secure is True
    assert cookie.expires == 10
    assert cookie.discard is False
    assert cookie.port == "80"
    assert cookie.port_specified is True
    assert cookie.version == 1
    assert cookie.comment == "c"
    assert cookie.get_nonstandard_attr("SameSite") == "Lax"
    assert cookie.get_nonstandard_attr("HttpOnly") is True
    stored = list(jar)
    assert len(stored) == 1
    assert stored[0].domain == ".x.com"
    assert stored[0].path == "/p"
    assert stored[0].expires == 10
    assert jar.get("a", domain=".x.com", path="/p") == "1"


def test_set_rejects_a_keyword_that_no_cookie_has():
    jar = RequestsCookieJar()
    with pytest.raises(TypeError):
        jar.set("a", "1", bogus=1)
    assert len(jar) == 0


def test_set_same_name_domain_and_path_replaces_the_value():
    jar = RequestsCookieJar()
    jar.set("a", "1")
    jar.set("a", "2")
    assert len(jar) == 1
    assert jar["a"] == "2"
    jar.set("a", "3", domain="x.com")
    assert len(jar) == 2
    assert jar.get("a", domain="x.com") == "3"
    assert jar.get("a", domain="") == "2"


def test_set_none_removes_the_cookie_and_returns_none():
    jar = RequestsCookieJar()
    jar.set("a", "1")
    jar.set("b", "2")
    assert jar.set("a", None) is None
    assert jar.items() == [("b", "2")]
    # removing what is not there changes nothing
    assert jar.set("a", None) is None
    assert jar.items() == [("b", "2")]


def test_set_none_with_domain_or_path_removes_only_the_matching_cookie():
    jar = RequestsCookieJar()
    jar.set("a", "1", domain="x.com")
    jar.set("a", "2", domain="y.com")
    jar.set("a", "3", domain="y.com", path="/p")
    jar.set("a", None, domain="x.com")
    assert jar.items() == [("a", "2"), ("a", "3")]
    jar.set("a", None, path="/p")
    assert jar.items() == [("a", "2")]
    jar.set("a", None, domain="y.com", path="/other")
    assert jar.items() == [("a", "2")]
    jar.set("a", None)
    assert jar.items() == []


def test_set_with_a_morsel_stores_the_morsel_under_its_own_key():
    morsel = Morsel()
    morsel.set("key", "value", "value")
    morsel["domain"] = "x.com"
    morsel["path"] = "/p"
    jar = RequestsCookieJar()
    cookie = jar.set("ignored", morsel)
    assert cookie.name == "key"
    assert cookie.value == "value"
    assert jar.keys() == ["key"]
    assert "ignored" not in jar
    assert jar.get("key", domain="x.com", path="/p") == "value"


def test_setitem_stores_replaces_and_removes():
    jar = RequestsCookieJar()
    jar["a"] = "1"
    assert jar.items() == [("a", "1")]
    assert list(jar)[0].domain == ""
    assert list(jar)[0].path == "/"
    jar["a"] = "2"
    assert jar.items() == [("a", "2")]
    jar["b"] = "3"
    assert jar.items() == [("a", "2"), ("b", "3")]
    jar["a"] = None
    assert jar.items() == [("b", "3")]


def test_setitem_with_a_morsel():
    morsel = Morsel()
    morsel.set("key", "value", "value")
    jar = RequestsCookieJar()
    jar["key"] = morsel
    assert jar.items() == [("key", "value")]
    assert list(jar)[0].discard is False


def test_getitem_returns_the_value_and_raises_key_error_when_missing():
    jar = three_cookie_jar()
    assert jar["a"] == "1"
    assert jar["b"] == "2"
    assert jar["c"] == "3"
    with pytest.raises(KeyError):
        jar["missing"]
    with pytest.raises(KeyError):
        RequestsCookieJar()["a"]


def test_getitem_raises_conflict_error_for_a_name_in_two_domains():
    jar = RequestsCookieJar()
    jar.set("a", "1", domain="x.com")
    jar.set("a", "2", domain="y.com")
    with pytest.raises(CookieConflictError):
        jar["a"]
    # the conflict error is a RuntimeError and no KeyError
    with pytest.raises(RuntimeError):
        jar["a"]
    assert not issubclass(CookieConflictError, KeyError)
    del jar["a"]
    jar.set("a", "3", domain="y.com")
    assert jar["a"] == "3"


def test_get_narrows_by_domain_and_path():
    jar = RequestsCookieJar()
    jar.set("a", "1", domain="x.com")
    jar.set("a", "2", domain="y.com")
    jar.set("a", "3", domain="y.com", path="/p")
    assert jar.get("a", domain="x.com") == "1"
    assert jar.get("a", domain="y.com", path="/") == "2"
    assert jar.get("a", domain="y.com", path="/p") == "3"
    assert jar.get("a", path="/p") == "3"
    assert jar.get("a", None, "x.com", "/") == "1"
    with pytest.raises(CookieConflictError):
        jar.get("a")
    with pytest.raises(CookieConflictError):
        jar.get("a", domain="y.com")
    with pytest.raises(CookieConflictError):
        jar.get("a", path="/")


def test_get_returns_the_default_when_nothing_matches():
    jar = three_cookie_jar()
    assert jar.get("missing") is None
    assert jar.get("missing", "fallback") == "fallback"
    assert jar.get("a", domain="a.com") is None
    assert jar.get("a", "fallback", domain="a.com") == "fallback"
    assert jar.get("a", "fallback", path="/x") == "fallback"
    assert jar.get("c", "fallback", domain="b.com", path="/x") == "3"


def test_empty_string_value_is_stored_and_found():
    jar = RequestsCookieJar()
    jar.set("a", "")
    assert len(jar) == 1
    assert jar["a"] == ""
    assert jar.get("a", "fallback") == ""
    assert "a" in jar
    assert jar.items() == [("a", "")]


def test_contains_looks_names_up():
    jar = three_cookie_jar()
    assert "a" in jar
    assert "c" in jar
    assert "missing" not in jar
    assert "1" not in jar
    assert "b.com" not in jar
    # a name that two cookies have is in the jar as well
    jar.set("a", "9", domain="z.com")
    assert "a" in jar
    del jar["a"]
    assert "a" not in jar


def test_delitem_removes_every_cookie_of_that_name():
    jar = RequestsCookieJar()
    jar.set("a", "1", domain="x.com")
    jar.set("a", "2", domain="y.com", path="/p")
    jar.set("b", "3", domain="x.com")
    del jar["a"]
    assert jar.items() == [("b", "3")]
    assert len(jar) == 1
    # deleting a name that is not there raises nothing and removes nothing
    del jar["a"]
    del jar["never"]
    assert jar.items() == [("b", "3")]
    jar.set("a", "4")
    assert jar["a"] == "4"
    assert len(jar) == 2


def test_keys_values_and_items_are_lists_in_jar_order():
    jar = three_cookie_jar()
    # cookies are grouped by domain, then path, each in the order it came
    assert jar.keys() == ["a", "c", "b"]
    assert jar.values() == ["1", "3", "2"]
    assert jar.items() == [("a", "1"), ("c", "3"), ("b", "2")]
    assert isinstance(jar.keys(), list)
    assert isinstance(jar.values(), list)
    assert isinstance(jar.items(), list)
    assert len(jar) == 3


def test_keys_values_and_items_repeat_names_that_several_cookies_have():
    jar = RequestsCookieJar()
    jar.set("a", "1", domain="x.com")
    jar.set("a", "2", domain="y.com")
    assert jar.keys() == ["a", "a"]
    assert jar.values() == ["1", "2"]
    assert jar.items() == [("a", "1"), ("a", "2")]
    assert len(jar) == 2


def test_iterkeys_itervalues_and_iteritems_are_one_pass_iterators():
    jar = three_cookie_jar()
    keys = jar.iterkeys()
    assert next(keys) == "a"
    assert list(keys) == ["c", "b"]
    assert list(keys) == []
    values = jar.itervalues()
    assert next(values) == "1"
    assert list(values) == ["3", "2"]
    assert list(values) == []
    items = jar.iteritems()
    assert next(items) == ("a", "1")
    assert list(items) == [("c", "3"), ("b", "2")]
    assert list(items) == []


def test_iterating_the_jar_gives_cookies_and_not_names():
    jar = three_cookie_jar()
    cookies = list(jar)
    assert len(cookies) == 3
    assert all(isinstance(cookie, cookielib.Cookie) for cookie in cookies)
    assert [cookie.name for cookie in cookies] == ["a", "c", "b"]
    assert [cookie.value for cookie in cookies] == ["1", "3", "2"]
    assert [cookie.domain for cookie in cookies] == ["b.com", "b.com", "a.com"]
    assert [cookie.path for cookie in cookies] == ["/", "/x", "/"]
    assert [cookie.name for cookie in iter(jar)] == ["a", "c", "b"]


def test_dict_of_a_jar_maps_names_to_values():
    jar = three_cookie_jar()
    assert dict(jar) == {"a": "1", "b": "2", "c": "3"}
    assert dict(jar.items()) == {"a": "1", "b": "2", "c": "3"}
    assert dict(jar.iteritems()) == {"a": "1", "b": "2", "c": "3"}
    assert dict(RequestsCookieJar()) == {}
