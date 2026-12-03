"""Domains, paths, copies, updates, policies and pickling of the jar."""

import pickle

from requests.compat import Morsel, cookielib
from requests.cookies import RequestsCookieJar, morsel_to_cookie


def three_cookie_jar():
    jar = RequestsCookieJar()
    jar.set("a", "1", domain="b.com")
    jar.set("b", "2", domain="a.com")
    jar.set("c", "3", domain="b.com", path="/x")
    return jar


def test_list_domains_names_each_domain_once_in_jar_order():
    jar = three_cookie_jar()
    assert jar.list_domains() == ["b.com", "a.com"]
    jar.set("d", "4")
    assert jar.list_domains() == ["b.com", "a.com", ""]
    del jar["b"]
    assert jar.list_domains() == ["b.com", ""]
    assert RequestsCookieJar().list_domains() == []


def test_list_paths_names_each_path_once_in_jar_order():
    jar = three_cookie_jar()
    assert jar.list_paths() == ["/", "/x"]
    jar.set("d", "4", domain="a.com", path="/y")
    assert jar.list_paths() == ["/", "/x", "/y"]
    del jar["c"]
    assert jar.list_paths() == ["/", "/y"]
    assert RequestsCookieJar().list_paths() == []


def test_multiple_domains_is_false_for_no_cookie_and_for_one():
    jar = RequestsCookieJar()
    assert jar.multiple_domains() is False
    jar.set("a", "1", domain="x.com")
    assert jar.multiple_domains() is False


def test_get_dict_filters_by_domain_and_path():
    jar = three_cookie_jar()
    assert jar.get_dict() == {"a": "1", "b": "2", "c": "3"}
    assert jar.get_dict("b.com") == {"a": "1", "c": "3"}
    assert jar.get_dict(domain="a.com") == {"b": "2"}
    assert jar.get_dict(path="/x") == {"c": "3"}
    assert jar.get_dict(path="/") == {"a": "1", "b": "2"}
    assert jar.get_dict("b.com", "/x") == {"c": "3"}
    assert jar.get_dict("a.com", "/x") == {}
    assert jar.get_dict("nowhere.com") == {}
    assert isinstance(jar.get_dict(), dict)


def test_get_dict_keeps_one_value_for_a_name_in_several_domains():
    jar = RequestsCookieJar()
    jar.set("a", "1", domain="x.com")
    jar.set("a", "2", domain="y.com")
    # no conflict error here: the cookie that comes last in the jar wins
    assert jar.get_dict() == {"a": "2"}
    assert jar.get_dict("x.com") == {"a": "1"}
    assert jar.get_dict("y.com") == {"a": "2"}


def test_set_cookie_adds_a_cookie_and_replaces_one_of_the_same_place():
    morsel = Morsel()
    morsel.set("key", "value", "value")
    morsel["domain"] = "x.com"
    morsel["path"] = "/p"
    jar = RequestsCookieJar()
    assert jar.set_cookie(morsel_to_cookie(morsel)) is None
    assert jar.items() == [("key", "value")]
    assert jar.list_domains() == ["x.com"]
    assert jar.list_paths() == ["/p"]

    morsel.set("key", "other", "other")
    jar.set_cookie(morsel_to_cookie(morsel))
    assert jar.items() == [("key", "other")]
    assert len(jar) == 1


def test_set_cookie_drops_escaped_quotes_from_a_quoted_value():
    jar = RequestsCookieJar()
    jar.set("quoted", '"x\\"y\\"z"')
    jar.set("bare", 'x\\"y')
    jar.set("open", '"x\\"y')
    jar.set("empty", '""')
    jar.set("one", '"')
    assert jar["quoted"] == '"xyz"'
    assert jar["bare"] == 'x\\"y'
    assert jar["open"] == '"x\\"y'
    assert jar["empty"] == '""'
    assert jar["one"] == '"'


def test_set_cookie_drops_escaped_quotes_of_a_cookie_made_elsewhere():
    morsel = Morsel()
    morsel.set("key", '"a\\"b"', '"a\\"b"')
    cookie = morsel_to_cookie(morsel)
    assert cookie.value == '"a\\"b"'
    jar = RequestsCookieJar()
    jar.set_cookie(cookie)
    assert jar["key"] == '"ab"'


def test_update_with_a_dictionary_sets_each_name():
    jar = RequestsCookieJar()
    jar.set("a", "1")
    assert jar.update({"a": "2", "b": "3"}) is None
    assert jar.items() == [("a", "2"), ("b", "3")]
    assert jar.list_domains() == [""]
    jar.update({})
    assert jar.items() == [("a", "2"), ("b", "3")]
    jar.update({"b": None})
    assert jar.items() == [("a", "2")]


def test_update_with_a_requests_jar_takes_cookies_with_their_domains():
    source = three_cookie_jar()
    jar = RequestsCookieJar()
    jar.set("a", "old", domain="b.com")
    jar.set("z", "9", domain="z.com")
    jar.update(source)
    assert jar.items() == [("a", "1"), ("c", "3"), ("z", "9"), ("b", "2")]
    assert jar.list_domains() == ["b.com", "z.com", "a.com"]
    assert jar.get("c", domain="b.com", path="/x") == "3"
    # the source keeps what it had, also when the target changes afterwards
    jar.set("a", "new", domain="b.com")
    del jar["b"]
    assert source.items() == [("a", "1"), ("c", "3"), ("b", "2")]


def test_update_with_a_plain_cookie_jar():
    plain = cookielib.CookieJar()
    for cookie in three_cookie_jar():
        plain.set_cookie(cookie)
    jar = RequestsCookieJar()
    jar.update(plain)
    assert jar.items() == [("a", "1"), ("c", "3"), ("b", "2")]
    assert jar.list_domains() == ["b.com", "a.com"]
    jar.update(cookielib.CookieJar())
    assert len(jar) == 3


def test_copy_has_the_same_cookies_and_is_independent():
    jar = three_cookie_jar()
    duplicate = jar.copy()
    assert isinstance(duplicate, RequestsCookieJar)
    assert duplicate.items() == [("a", "1"), ("c", "3"), ("b", "2")]
    assert duplicate.list_domains() == ["b.com", "a.com"]
    assert duplicate.list_paths() == ["/", "/x"]

    duplicate.set("d", "4")
    del duplicate["a"]
    assert jar.items() == [("a", "1"), ("c", "3"), ("b", "2")]
    jar.set("b", "changed", domain="a.com")
    assert duplicate.items() == [("c", "3"), ("b", "2"), ("d", "4")]


def test_copy_of_an_empty_jar_is_empty():
    duplicate = RequestsCookieJar().copy()
    assert isinstance(duplicate, RequestsCookieJar)
    assert len(duplicate) == 0
    duplicate.set("a", "1")
    assert duplicate.items() == [("a", "1")]


def test_get_policy_returns_the_policy_of_the_jar():
    class MarkedPolicy(cookielib.DefaultCookiePolicy):
        marker = "marked"

    jar = RequestsCookieJar()
    assert isinstance(jar.get_policy(), cookielib.CookiePolicy)
    assert jar.get_policy().rfc2965 is False

    jar.set_policy(MarkedPolicy(rfc2965=True))
    assert isinstance(jar.get_policy(), MarkedPolicy)
    assert jar.get_policy().marker == "marked"
    assert jar.get_policy().rfc2965 is True

    built = RequestsCookieJar(policy=MarkedPolicy())
    assert isinstance(built.get_policy(), MarkedPolicy)
    assert built.get_policy().rfc2965 is False


def test_copy_carries_the_policy_over():
    jar = RequestsCookieJar()
    jar.set_policy(cookielib.DefaultCookiePolicy(rfc2965=True))
    jar.set("a", "1")
    duplicate = jar.copy()
    assert duplicate.get_policy().rfc2965 is True
    assert RequestsCookieJar().copy().get_policy().rfc2965 is False


def test_pickle_round_trip_keeps_cookies_and_policy():
    jar = three_cookie_jar()
    jar.set_policy(cookielib.DefaultCookiePolicy(rfc2965=True))
    loaded = pickle.loads(pickle.dumps(jar))
    assert isinstance(loaded, RequestsCookieJar)
    assert loaded.items() == [("a", "1"), ("c", "3"), ("b", "2")]
    assert loaded.list_domains() == ["b.com", "a.com"]
    assert loaded.get("c", domain="b.com", path="/x") == "3"
    assert loaded.get_policy().rfc2965 is True

    # the loaded jar works like a new one and is apart from the first
    loaded.set("d", "4")
    del loaded["a"]
    assert loaded.items() == [("c", "3"), ("b", "2"), ("d", "4")]
    assert jar.items() == [("a", "1"), ("c", "3"), ("b", "2")]


def test_pickle_round_trip_of_an_empty_jar():
    loaded = pickle.loads(pickle.dumps(RequestsCookieJar()))
    assert len(loaded) == 0
    loaded["a"] = "1"
    assert loaded.items() == [("a", "1")]


def test_getstate_gives_a_picklable_dict_that_setstate_takes():
    jar = three_cookie_jar()
    state = jar.__getstate__()
    assert isinstance(state, dict)
    assert all(isinstance(key, str) for key in state)
    # a state that held the lock of the jar could not be pickled
    state = pickle.loads(pickle.dumps(state))

    restored = RequestsCookieJar()
    restored.set("gone", "x")
    assert restored.__setstate__(state) is None
    assert restored.items() == [("a", "1"), ("c", "3"), ("b", "2")]
    assert restored.list_paths() == ["/", "/x"]
    restored.set("d", "4")
    assert len(restored) == 4
    assert len(jar) == 3
