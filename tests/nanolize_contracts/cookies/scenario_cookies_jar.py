"""Inputs to ``RequestsCookieJar`` whose results are recorded on the original."""

import pickle

from requests.compat import Morsel, cookielib
from requests.cookies import RequestsCookieJar, morsel_to_cookie


def three_cookie_jar():
    jar = RequestsCookieJar()
    jar.set("a", "1", domain="b.com")
    jar.set("b", "2", domain="a.com")
    jar.set("c", "3", domain="b.com", path="/x")
    return jar


def same_name_jar():
    jar = RequestsCookieJar()
    jar.set("a", "1", domain="x.com")
    jar.set("a", "2", domain="y.com")
    jar.set("a", "3", domain="y.com", path="/p")
    return jar


def cookie_fields(cookie):
    return {
        "version": cookie.version,
        "name": cookie.name,
        "value": cookie.value,
        "port": cookie.port,
        "port_specified": cookie.port_specified,
        "domain": cookie.domain,
        "domain_specified": cookie.domain_specified,
        "domain_initial_dot": cookie.domain_initial_dot,
        "path": cookie.path,
        "path_specified": cookie.path_specified,
        "secure": cookie.secure,
        "expires": cookie.expires,
        "discard": cookie.discard,
        "comment": cookie.comment,
        "comment_url": cookie.comment_url,
        "httponly": cookie.get_nonstandard_attr("HttpOnly", "absent"),
        "rfc2109": cookie.rfc2109,
    }


def scenario_getitem_missing_name():
    return three_cookie_jar()["missing"]


def scenario_getitem_name_in_empty_jar():
    return RequestsCookieJar()["a"]


def scenario_getitem_name_in_two_domains():
    return same_name_jar()["a"]


def scenario_get_name_in_two_domains_without_domain():
    return same_name_jar().get("a", "fallback")


def scenario_get_name_in_two_paths_of_one_domain():
    return same_name_jar().get("a", domain="y.com")


def scenario_get_name_narrowed_to_one_cookie():
    jar = same_name_jar()
    return [
        jar.get("a", domain="x.com"),
        jar.get("a", domain="y.com", path="/"),
        jar.get("a", path="/p"),
        jar.get("a", "fallback", domain="z.com"),
        jar.get("a", "fallback", domain="x.com", path="/p"),
    ]


def scenario_dict_of_jar_with_name_in_two_domains():
    return dict(same_name_jar())


def scenario_contains_name_in_two_domains():
    jar = same_name_jar()
    return ["a" in jar, "b" in jar]


def scenario_contains_key_that_is_no_string():
    jar = three_cookie_jar()
    return [1 in jar, None in jar, ("a", "1") in jar]


def scenario_set_unknown_keyword():
    return RequestsCookieJar().set("a", "1", bogus=1)


def scenario_set_all_cookie_keywords():
    jar = RequestsCookieJar()
    cookie = jar.set(
        "a",
        "1",
        version=1,
        port="80",
        domain=".x.com",
        path="/p",
        secure=True,
        expires=10,
        discard=False,
        comment="c",
        comment_url="u",
        rest={"HttpOnly": True},
        rfc2109=True,
    )
    return [cookie_fields(cookie), [cookie_fields(stored) for stored in jar]]


def scenario_set_name_and_value_only():
    jar = RequestsCookieJar()
    cookie = jar.set("a", "1")
    return [cookie_fields(cookie), [cookie_fields(stored) for stored in jar]]


def scenario_set_none_for_missing_name():
    jar = three_cookie_jar()
    result = jar.set("missing", None)
    return [result, jar.items()]


def scenario_set_none_with_domain():
    jar = same_name_jar()
    result = jar.set("a", None, domain="y.com")
    return [result, jar.items(), jar.list_domains()]


def scenario_set_morsel_under_another_name():
    morsel = Morsel()
    morsel.set("key", "value", "value")
    morsel["domain"] = "x.com"
    jar = RequestsCookieJar()
    cookie = jar.set("other", morsel, domain="ignored.com")
    return [cookie_fields(cookie), jar.items(), jar.list_domains()]


def scenario_setitem_none_for_name_in_two_domains():
    jar = same_name_jar()
    jar["a"] = None
    return [jar.items(), len(jar)]


def scenario_delitem_missing_name():
    jar = three_cookie_jar()
    del jar["missing"]
    return jar.items()


def scenario_delitem_twice_then_set_again():
    jar = three_cookie_jar()
    del jar["a"]
    del jar["a"]
    jar["a"] = "again"
    return [jar.items(), jar.list_domains()]


def scenario_keys_values_items_of_three_cookies_in_two_domains():
    jar = three_cookie_jar()
    return [jar.keys(), jar.values(), jar.items()]


def scenario_iteration_of_three_cookies_in_two_domains():
    return [cookie_fields(cookie) for cookie in three_cookie_jar()]


def scenario_multiple_domains_one_cookie_in_each_of_two_domains():
    jar = RequestsCookieJar()
    jar.set("a", "1", domain="x.com")
    jar.set("b", "2", domain="y.com")
    return jar.multiple_domains()


def scenario_multiple_domains_two_cookies_in_one_domain():
    jar = RequestsCookieJar()
    jar.set("a", "1", domain="x.com")
    jar.set("b", "2", domain="x.com")
    return jar.multiple_domains()


def scenario_multiple_domains_two_cookies_without_domain():
    jar = RequestsCookieJar()
    jar.set("a", "1")
    jar.set("b", "2")
    return jar.multiple_domains()


def scenario_multiple_domains_three_cookies_in_two_domains():
    return three_cookie_jar().multiple_domains()


def scenario_list_domains_and_paths_of_name_in_two_domains():
    jar = same_name_jar()
    return [jar.list_domains(), jar.list_paths()]


def scenario_get_dict_of_name_in_two_domains():
    jar = same_name_jar()
    return [
        jar.get_dict(),
        jar.get_dict("x.com"),
        jar.get_dict("y.com"),
        jar.get_dict("y.com", "/"),
        jar.get_dict(path="/p"),
        jar.get_dict(""),
    ]


def scenario_quoted_values_with_escaped_quotes():
    jar = RequestsCookieJar()
    jar.set("a", '"x\\"y\\"z"')
    jar.set("b", 'x\\"y')
    jar.set("c", '"x\\"y')
    jar.set("d", 'x\\"y"')
    jar.set("e", '"\\""')
    jar.set("f", '"')
    jar.set("g", '"x\\\\"y"')
    return jar.items()


def scenario_empty_string_value():
    jar = RequestsCookieJar()
    jar.set("a", "")
    return [jar["a"], jar.get("a", "fallback"), "a" in jar, jar.items()]


def scenario_update_with_dictionary_then_jar():
    jar = RequestsCookieJar()
    jar.set("a", "1")
    jar.update({"a": "2", "k": "v"})
    first = jar.items()
    jar.update(three_cookie_jar())
    return [first, jar.items(), jar.list_domains()]


def scenario_update_with_itself():
    jar = three_cookie_jar()
    jar.update(jar.copy())
    return [jar.items(), len(jar)]


def scenario_copy_then_change_both():
    jar = three_cookie_jar()
    duplicate = jar.copy()
    duplicate.set("d", "4")
    jar.set("a", None)
    return [jar.items(), duplicate.items()]


def scenario_copy_keeps_cookie_attributes():
    jar = RequestsCookieJar()
    jar.set("a", "1", domain=".x.com", path="/p", secure=True, expires=10)
    return [cookie_fields(cookie) for cookie in jar.copy()]


def scenario_pickle_round_trip_then_set():
    jar = three_cookie_jar()
    loaded = pickle.loads(pickle.dumps(jar))
    loaded.set("d", "4", domain="b.com")
    return [jar.items(), loaded.items(), loaded.list_domains()]


def scenario_setstate_with_pickled_state_of_another_jar():
    state = pickle.loads(pickle.dumps(three_cookie_jar().__getstate__()))
    jar = RequestsCookieJar()
    jar.set("gone", "x")
    jar.__setstate__(state)
    jar.set("d", "4")
    return [jar.items(), jar.list_domains()]


def scenario_pop_existing_name():
    jar = three_cookie_jar()
    value = jar.pop("b")
    return [value, jar.items()]


def scenario_pop_missing_name_with_default():
    jar = three_cookie_jar()
    value = jar.pop("missing", "fallback")
    return [value, jar.items()]


def scenario_pop_missing_name():
    return three_cookie_jar().pop("missing")


def scenario_setdefault_missing_then_existing_name():
    jar = three_cookie_jar()
    return [jar.setdefault("n", "v"), jar.setdefault("n", "w"), jar.items()]


def scenario_clear_then_set():
    jar = three_cookie_jar()
    jar.clear()
    empty = jar.items()
    jar.set("a", "1")
    return [empty, jar.items()]


def scenario_clear_one_domain():
    jar = three_cookie_jar()
    jar.clear("b.com")
    return [jar.items(), jar.list_domains()]


def scenario_jar_compared_with_dictionary_and_copy():
    jar = three_cookie_jar()
    return [
        jar == {"a": "1", "b": "2", "c": "3"},
        jar == {"a": "1"},
        jar == jar.copy(),
        jar == RequestsCookieJar(),
    ]


def scenario_repr_and_str_of_jar_with_one_cookie():
    jar = RequestsCookieJar()
    jar.set("a", "1", domain="b.com")
    return [repr(jar), str(jar)]


def scenario_repr_of_empty_jar():
    return repr(RequestsCookieJar())


def scenario_set_cookie_of_same_morsel_twice_then_with_new_value():
    morsel = Morsel()
    morsel.set("key", "value", "value")
    morsel["path"] = "/p"
    jar = RequestsCookieJar()
    jar.set_cookie(morsel_to_cookie(morsel))
    jar.set_cookie(morsel_to_cookie(morsel))
    first = jar.items()
    morsel.set("key", '"a\\"b"', '"a\\"b"')
    jar.set_cookie(morsel_to_cookie(morsel))
    return [first, jar.items(), jar.list_paths(), len(jar)]


def scenario_get_policy_of_new_jar_and_of_copy():
    jar = RequestsCookieJar()
    jar.set_policy(cookielib.DefaultCookiePolicy(rfc2965=True, strict_domain=True))
    policy = jar.copy().get_policy()
    default = RequestsCookieJar().get_policy()
    return [
        policy.rfc2965,
        policy.strict_domain,
        default.rfc2965,
        default.strict_domain,
        isinstance(default, cookielib.DefaultCookiePolicy),
    ]
