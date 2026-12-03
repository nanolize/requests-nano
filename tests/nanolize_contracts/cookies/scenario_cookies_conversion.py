"""Inputs to ``cookiejar_from_dict`` and ``morsel_to_cookie``, recorded."""

from requests.compat import Morsel, cookielib
from requests.cookies import RequestsCookieJar, cookiejar_from_dict, morsel_to_cookie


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


def named_morsel():
    morsel = Morsel()
    morsel.set("key", "value", "value")
    return morsel


def scenario_morsel_without_name_or_value():
    return cookie_fields(morsel_to_cookie(Morsel()))


def scenario_morsel_with_name_and_value_only():
    return cookie_fields(morsel_to_cookie(named_morsel()))


def scenario_morsel_with_every_attribute():
    morsel = named_morsel()
    morsel["expires"] = "Wed, 09-Jun-2021 10:18:14 GMT"
    morsel["path"] = "/p"
    morsel["comment"] = "hi"
    morsel["domain"] = ".x.com"
    morsel["secure"] = True
    morsel["httponly"] = True
    morsel["version"] = "1"
    return cookie_fields(morsel_to_cookie(morsel))


def scenario_morsel_with_coded_value():
    morsel = Morsel()
    morsel.set("key", "a b", '"a b"')
    return cookie_fields(morsel_to_cookie(morsel))


def scenario_morsel_expires_at_epoch():
    morsel = named_morsel()
    morsel["expires"] = "Thu, 01-Jan-1970 00:00:00 GMT"
    return morsel_to_cookie(morsel).expires


def scenario_morsel_expires_before_epoch():
    morsel = named_morsel()
    morsel["expires"] = "Wed, 31-Dec-1969 23:59:00 GMT"
    return morsel_to_cookie(morsel).expires


def scenario_morsel_expires_with_wrong_weekday():
    morsel = named_morsel()
    morsel["expires"] = "Mon, 09-Jun-2021 10:18:14 GMT"
    return morsel_to_cookie(morsel).expires


def scenario_morsel_expires_without_dashes():
    morsel = named_morsel()
    morsel["expires"] = "Thu, 01 Jan 1970 00:00:01 GMT"
    return morsel_to_cookie(morsel).expires


def scenario_morsel_expires_empty_string():
    morsel = named_morsel()
    morsel["expires"] = ""
    return morsel_to_cookie(morsel).expires


def scenario_morsel_max_age_word():
    morsel = named_morsel()
    morsel["max-age"] = "woops"
    return morsel_to_cookie(morsel).expires


def scenario_morsel_max_age_decimal_string():
    morsel = named_morsel()
    morsel["max-age"] = "1.5"
    return morsel_to_cookie(morsel).expires


def scenario_morsel_max_age_zero_number_with_expires():
    morsel = named_morsel()
    morsel["max-age"] = 0
    morsel["expires"] = "Thu, 01-Jan-1970 00:01:00 GMT"
    return morsel_to_cookie(morsel).expires


def scenario_morsel_max_age_word_with_valid_expires():
    morsel = named_morsel()
    morsel["max-age"] = "soon"
    morsel["expires"] = "Thu, 01-Jan-1970 00:01:00 GMT"
    return morsel_to_cookie(morsel).expires


def scenario_morsel_version_zero_string():
    morsel = named_morsel()
    morsel["version"] = "0"
    return morsel_to_cookie(morsel).version


def scenario_from_dict_none():
    jar = cookiejar_from_dict(None)
    return [isinstance(jar, RequestsCookieJar), jar.items()]


def scenario_from_dict_empty():
    jar = cookiejar_from_dict({})
    return [isinstance(jar, RequestsCookieJar), jar.items()]


def scenario_from_dict_two_names():
    jar = cookiejar_from_dict({"b": "2", "a": "1"})
    return [cookie_fields(cookie) for cookie in jar]


def scenario_from_dict_into_jar_with_overwrite():
    jar = RequestsCookieJar()
    jar.set("a", "old")
    jar.set("a", "elsewhere", domain="x.com")
    result = cookiejar_from_dict({"a": "new", "b": "2"}, jar)
    return [result.items(), jar.items(), jar.list_domains()]


def scenario_from_dict_into_jar_without_overwrite():
    jar = RequestsCookieJar()
    jar.set("a", "elsewhere", domain="x.com")
    result = cookiejar_from_dict({"a": "new", "b": "2"}, jar, overwrite=False)
    return [result.items(), jar.items(), jar.list_domains()]


def scenario_from_dict_into_plain_cookie_jar():
    plain = cookielib.CookieJar()
    result = cookiejar_from_dict({"a": "1", "b": "2"}, plain)
    return [
        isinstance(result, RequestsCookieJar),
        [(cookie.name, cookie.value) for cookie in result],
        [(cookie.name, cookie.value) for cookie in plain],
    ]


def scenario_from_dict_none_into_filled_jar():
    jar = RequestsCookieJar()
    jar.set("a", "1")
    return cookiejar_from_dict(None, jar, overwrite=False).items()


def scenario_from_dict_quoted_value():
    return cookiejar_from_dict({"a": '"x\\"y"', "b": 'x\\"y'}).items()


def scenario_from_dict_twice_into_same_jar():
    jar = cookiejar_from_dict({"a": "1"})
    cookiejar_from_dict({"a": "2", "b": "3"}, jar, overwrite=False)
    first = jar.items()
    cookiejar_from_dict({"a": "2", "b": "4"}, jar)
    return [first, jar.items()]
