"""Stands for TestRequests::test_basic_auth_str_is_always_native of test_requests.

The original calls the private requests.auth._basic_auth_str.  The same string
is what the public HTTPBasicAuth writes into the Authorization header of a
request, which is where this test reads it.
"""

import pytest

import requests
from requests.auth import HTTPBasicAuth
from requests.compat import builtin_str


@pytest.mark.parametrize(
    "username, password, auth_str",
    (
        ("test", "test", "Basic dGVzdDp0ZXN0"),
        (
            "имя".encode(),
            "пароль".encode(),
            "Basic 0LjQvNGPOtC/0LDRgNC+0LvRjA==",
        ),
    ),
)
def test_basic_auth_str_is_always_native(username, password, auth_str):
    prepared = requests.Request("GET", "http://example.com/").prepare()
    HTTPBasicAuth(username, password)(prepared)
    s = prepared.headers["Authorization"]
    assert isinstance(s, builtin_str)
    assert s == auth_str
