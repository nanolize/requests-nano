"""Inputs for the string helpers of requests, direct and through a request."""

import requests
from requests.auth import HTTPBasicAuth
from requests.cookies import RequestsCookieJar
from requests.utils import to_native_string

URL = "http://example.com/"


def scenario_native_string_non_ascii_bytes_default_encoding():
    return to_native_string("пароль".encode())


def scenario_native_string_truncated_utf8_bytes():
    return to_native_string(b"abc\xe2\x98", "utf-8")


def scenario_native_string_bytes_with_unknown_encoding():
    return to_native_string(b"abc", "no-such-codec")


def scenario_native_string_str_with_unknown_encoding():
    return to_native_string("abc", "no-such-codec")


def scenario_native_string_utf8_bytes_with_symbols():
    return to_native_string("é ☃ 日本".encode(), "utf-8")


def scenario_native_string_utf8_sig_bytes():
    return to_native_string(b"\xef\xbb\xbfabc", "utf-8-sig")


def scenario_native_string_upper_case_encoding_name():
    return [to_native_string(b"abc", "ASCII"), to_native_string(b"\xc3\xa9", "UTF8")]


def scenario_native_string_control_and_whitespace_bytes():
    return to_native_string(b" \t\r\n\x00 a ")


def scenario_native_string_latin1_high_bytes():
    return to_native_string(bytes(range(0xF8, 0x100)), "latin-1")


def scenario_method_mixed_case_bytes():
    prepared = requests.PreparedRequest()
    prepared.prepare_method(b"pAtCh")
    return [prepared.method, repr(prepared)]


def scenario_method_non_ascii_bytes():
    prepared = requests.PreparedRequest()
    prepared.prepare_method("gét".encode())
    return prepared.method


def scenario_method_non_ascii_text():
    prepared = requests.PreparedRequest()
    prepared.prepare_method("gét")
    return prepared.method


def scenario_header_non_ascii_bytes_name():
    prepared = requests.PreparedRequest()
    prepared.prepare_headers({"X-é".encode(): "1"})
    return list(prepared.headers.items())


def scenario_header_same_name_as_bytes_and_text():
    prepared = requests.PreparedRequest()
    prepared.prepare_headers({b"X-Same": "bytes", "x-same": "text", "X-Other": "o"})
    return list(prepared.headers.items())


def scenario_header_non_ascii_text_name_and_value():
    prepared = requests.PreparedRequest()
    prepared.prepare_headers({"X-é": "ü", "X-Plain": "\x7f"})
    return list(prepared.headers.items())


def scenario_header_value_of_wrong_type_after_valid_header():
    prepared = requests.PreparedRequest()
    prepared.prepare_headers({b"X-Good": "1", "X-Number": 1})
    return list(prepared.headers.items())


def scenario_header_name_of_wrong_type():
    prepared = requests.PreparedRequest()
    prepared.prepare_headers({b"X-Good": "1", 5: "five"})
    return list(prepared.headers.items())


def scenario_params_bytes_with_existing_query_and_fragment():
    prepared = requests.PreparedRequest()
    prepared.prepare_url("http://example.com/p?x=0#frag", b"a=1&b=x%20y")
    return prepared.url


def scenario_params_empty_bytes():
    prepared = requests.PreparedRequest()
    prepared.prepare_url(URL, b"")
    return prepared.url


def scenario_host_non_ascii_upper_case():
    prepared = requests.PreparedRequest()
    prepared.prepare_url("http://BÜCHER.Example/Path", None)
    return prepared.url


def scenario_host_ascii_upper_case_with_wildcard_inside():
    prepared = requests.PreparedRequest()
    prepared.prepare_url("http://Sub*Domain.Example.COM", None)
    return prepared.url


def scenario_host_leading_dot():
    prepared = requests.PreparedRequest()
    prepared.prepare_url("http://.example.com/path", None)
    return prepared.url


def scenario_host_leading_wildcard_with_port():
    prepared = requests.PreparedRequest()
    prepared.prepare_url("https://*.example.com:8443/", None)
    return prepared.url


def scenario_basic_auth_latin1_text_credentials():
    prepared = requests.Request("GET", URL).prepare()
    HTTPBasicAuth("üser", "pässword")(prepared)
    return prepared.headers["Authorization"]


def scenario_basic_auth_empty_credentials():
    prepared = requests.Request("GET", URL).prepare()
    HTTPBasicAuth("", "")(prepared)
    return prepared.headers["Authorization"]


def scenario_basic_auth_mixed_bytes_and_text_credentials():
    prepared = requests.Request("GET", URL).prepare()
    HTTPBasicAuth(b"user:name", "pass word")(prepared)
    return prepared.headers["Authorization"]


def scenario_basic_auth_set_twice_on_one_request():
    prepared = requests.Request("GET", URL).prepare()
    HTTPBasicAuth("first", "one")(prepared)
    first = prepared.headers["Authorization"]
    HTTPBasicAuth("second", "two")(prepared)
    return [first, prepared.headers["Authorization"], len(prepared.headers)]


def scenario_cookie_header_for_utf8_bytes_host_header():
    jar = RequestsCookieJar()
    jar.set("mine", "1", domain="bücher.example", path="/")
    jar.set("other", "2", domain="example.org", path="/")
    request = requests.Request(
        "GET",
        "http://127.0.0.1/path",
        headers={"Host": "bücher.example".encode()},
        cookies=jar,
    )
    return request.prepare().headers.get("Cookie")


def scenario_cookie_header_for_host_header_with_port():
    jar = RequestsCookieJar()
    jar.set("mine", "1", domain="example.org", path="/")
    jar.set("deep", "2", domain="example.org", path="/other")
    request = requests.Request(
        "GET",
        "http://127.0.0.1:8080/path?q=1",
        headers={"Host": b"example.org:8080"},
        cookies=jar,
    )
    return request.prepare().headers.get("Cookie")
