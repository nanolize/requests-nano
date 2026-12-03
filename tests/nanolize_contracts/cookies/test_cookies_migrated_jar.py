"""Cookie jar tests of the original suite, entered through the public names."""

import pytest

from requests.compat import cookielib
from requests.cookies import CookieConflictError, RequestsCookieJar


def test_cookie_as_dict_keeps_len():
    key = "some_cookie"
    value = "some_value"

    key1 = "some_cookie1"
    value1 = "some_value1"

    jar = RequestsCookieJar()
    jar.set(key, value)
    jar.set(key1, value1)

    d1 = dict(jar)
    d2 = dict(jar.iteritems())
    d3 = dict(jar.items())

    assert len(jar) == 2
    assert len(d1) == 2
    assert len(d2) == 2
    assert len(d3) == 2


def test_cookie_as_dict_keeps_items():
    key = "some_cookie"
    value = "some_value"

    key1 = "some_cookie1"
    value1 = "some_value1"

    jar = RequestsCookieJar()
    jar.set(key, value)
    jar.set(key1, value1)

    d1 = dict(jar)
    d2 = dict(jar.iteritems())
    d3 = dict(jar.items())

    assert d1["some_cookie"] == "some_value"
    assert d2["some_cookie"] == "some_value"
    assert d3["some_cookie1"] == "some_value1"


def test_cookie_as_dict_keys():
    key = "some_cookie"
    value = "some_value"

    key1 = "some_cookie1"
    value1 = "some_value1"

    jar = RequestsCookieJar()
    jar.set(key, value)
    jar.set(key1, value1)

    keys = jar.keys()
    assert keys == list(keys)
    # make sure one can use keys multiple times
    assert list(keys) == list(keys)


def test_cookie_as_dict_values():
    key = "some_cookie"
    value = "some_value"

    key1 = "some_cookie1"
    value1 = "some_value1"

    jar = RequestsCookieJar()
    jar.set(key, value)
    jar.set(key1, value1)

    values = jar.values()
    assert values == list(values)
    # make sure one can use values multiple times
    assert list(values) == list(values)


def test_cookie_as_dict_items():
    key = "some_cookie"
    value = "some_value"

    key1 = "some_cookie1"
    value1 = "some_value1"

    jar = RequestsCookieJar()
    jar.set(key, value)
    jar.set(key1, value1)

    items = jar.items()
    assert items == list(items)
    # make sure one can use items multiple times
    assert list(items) == list(items)


def test_cookie_duplicate_names_different_domains():
    key = "some_cookie"
    value = "some_value"
    domain1 = "test1.com"
    domain2 = "test2.com"

    jar = RequestsCookieJar()
    jar.set(key, value, domain=domain1)
    jar.set(key, value, domain=domain2)
    assert key in jar
    items = jar.items()
    assert len(items) == 2

    # Verify that CookieConflictError is raised if domain is not specified
    with pytest.raises(CookieConflictError):
        jar.get(key)

    # Verify that CookieConflictError is not raised if domain is specified
    cookie = jar.get(key, domain=domain1)
    assert cookie == value


def test_cookie_duplicate_names_raises_cookie_conflict_error():
    key = "some_cookie"
    value = "some_value"
    path = "some_path"

    jar = RequestsCookieJar()
    jar.set(key, value, path=path)
    jar.set(key, value)
    with pytest.raises(CookieConflictError):
        jar.get(key)


def test_cookie_policy_copy():
    class MyCookiePolicy(cookielib.DefaultCookiePolicy):
        pass

    jar = RequestsCookieJar()
    jar.set_policy(MyCookiePolicy())
    assert isinstance(jar.copy().get_policy(), MyCookiePolicy)
