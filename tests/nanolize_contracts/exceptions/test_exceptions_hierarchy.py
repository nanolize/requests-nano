"""The hierarchy of the exceptions of requests, seen through raised instances."""

import builtins

import pytest
import urllib3.exceptions

import requests
import requests.compat
import requests.exceptions

# Every class that may catch an exception of the library in these tests, by a label.
CATCHERS = {
    "RequestException": requests.exceptions.RequestException,
    "InvalidJSONError": requests.exceptions.InvalidJSONError,
    "JSONDecodeError": requests.exceptions.JSONDecodeError,
    "HTTPError": requests.exceptions.HTTPError,
    "ConnectionError": requests.exceptions.ConnectionError,
    "ProxyError": requests.exceptions.ProxyError,
    "SSLError": requests.exceptions.SSLError,
    "Timeout": requests.exceptions.Timeout,
    "ConnectTimeout": requests.exceptions.ConnectTimeout,
    "ReadTimeout": requests.exceptions.ReadTimeout,
    "URLRequired": requests.URLRequired,
    "TooManyRedirects": requests.exceptions.TooManyRedirects,
    "MissingSchema": requests.exceptions.MissingSchema,
    "InvalidSchema": requests.exceptions.InvalidSchema,
    "InvalidURL": requests.exceptions.InvalidURL,
    "InvalidHeader": requests.exceptions.InvalidHeader,
    "InvalidProxyURL": requests.exceptions.InvalidProxyURL,
    "ChunkedEncodingError": requests.exceptions.ChunkedEncodingError,
    "ContentDecodingError": requests.exceptions.ContentDecodingError,
    "RetryError": requests.exceptions.RetryError,
    "UnrewindableBodyError": requests.exceptions.UnrewindableBodyError,
    "builtin OSError": OSError,
    "builtin IOError": IOError,
    "builtin ValueError": ValueError,
    "builtin TypeError": TypeError,
    "builtin ConnectionError": builtins.ConnectionError,
    "builtin TimeoutError": TimeoutError,
    "compat JSONDecodeError": requests.compat.JSONDecodeError,
    "urllib3 HTTPError": urllib3.exceptions.HTTPError,
}

BASE = {"RequestException", "builtin OSError", "builtin IOError"}
JSON = {"JSONDecodeError", "compat JSONDecodeError"}

# label of a class -> the labels of all classes that catch an instance of it.
CAUGHT_BY = {
    "RequestException": BASE,
    "InvalidJSONError": BASE | {"InvalidJSONError"},
    "JSONDecodeError": BASE | JSON | {"InvalidJSONError", "builtin ValueError"},
    "HTTPError": BASE | {"HTTPError"},
    "ConnectionError": BASE | {"ConnectionError"},
    "ProxyError": BASE | {"ProxyError", "ConnectionError"},
    "SSLError": BASE | {"SSLError", "ConnectionError"},
    "Timeout": BASE | {"Timeout"},
    "ConnectTimeout": BASE | {"ConnectTimeout", "ConnectionError", "Timeout"},
    "ReadTimeout": BASE | {"ReadTimeout", "Timeout"},
    "URLRequired": BASE | {"URLRequired"},
    "TooManyRedirects": BASE | {"TooManyRedirects"},
    "MissingSchema": BASE | {"MissingSchema", "builtin ValueError"},
    "InvalidSchema": BASE | {"InvalidSchema", "builtin ValueError"},
    "InvalidURL": BASE | {"InvalidURL", "builtin ValueError"},
    "InvalidHeader": BASE | {"InvalidHeader", "builtin ValueError"},
    "InvalidProxyURL": BASE | {"InvalidProxyURL", "InvalidURL", "builtin ValueError"},
    "ChunkedEncodingError": BASE | {"ChunkedEncodingError"},
    "ContentDecodingError": BASE | {"ContentDecodingError", "urllib3 HTTPError"},
    "RetryError": BASE | {"RetryError"},
    "UnrewindableBodyError": BASE | {"UnrewindableBodyError"},
}

# The names that the package itself gives, beside those of requests.exceptions.
TOP_LEVEL = [
    ("ConnectTimeout", requests.ConnectTimeout, requests.exceptions.ConnectTimeout),
    ("ConnectionError", requests.ConnectionError, requests.exceptions.ConnectionError),
    ("HTTPError", requests.HTTPError, requests.exceptions.HTTPError),
    ("ReadTimeout", requests.ReadTimeout, requests.exceptions.ReadTimeout),
    (
        "RequestException",
        requests.RequestException,
        requests.exceptions.RequestException,
    ),
    ("Timeout", requests.Timeout, requests.exceptions.Timeout),
    (
        "TooManyRedirects",
        requests.TooManyRedirects,
        requests.exceptions.TooManyRedirects,
    ),
]


def make(label):
    """An instance of the class with that label, made the way a user makes one."""
    if label == "JSONDecodeError":
        return requests.exceptions.JSONDecodeError("Expecting value", "x", 0)
    return CATCHERS[label]("boom")


def catches(catcher, error):
    """Whether an except clause for ``catcher`` catches ``error`` when it is raised."""
    try:
        raise error
    except catcher:
        return True
    except Exception:
        return False


def test_the_table_names_every_exception_class():
    # Guards the tables above, and makes one instance of each class.
    assert len(CAUGHT_BY) == 21
    made = {label: make(label) for label in CAUGHT_BY}
    assert sorted(made) == sorted(CAUGHT_BY)
    for label, error in made.items():
        assert isinstance(error, CATCHERS[label])
        assert isinstance(error, Exception)


@pytest.mark.parametrize("label", sorted(CAUGHT_BY))
def test_instance_is_caught_by_exactly_its_ancestors(label):
    error = make(label)
    caught_by = {name for name, catcher in CATCHERS.items() if catches(catcher, error)}
    assert caught_by == CAUGHT_BY[label] | {label}


@pytest.mark.parametrize("label", sorted(CAUGHT_BY))
def test_subclass_relation_matches_the_instances(label):
    error = make(label)
    cls = CATCHERS[label]
    related = {name for name, other in CATCHERS.items() if issubclass(cls, other)}
    assert related == CAUGHT_BY[label] | {label}
    assert isinstance(error, cls)


@pytest.mark.parametrize(
    "name, top, module_level", TOP_LEVEL, ids=[row[0] for row in TOP_LEVEL]
)
def test_top_level_name_and_module_name_catch_each_other(name, top, module_level):
    assert catches(module_level, top("boom"))
    assert catches(top, module_level("boom"))
    assert repr(top("boom")) == f"{name}('boom')"
    assert repr(module_level("boom")) == f"{name}('boom')"


def test_top_level_json_decode_error_and_module_name_catch_each_other():
    top = requests.JSONDecodeError("Expecting value", "x", 0)
    module_level = requests.exceptions.JSONDecodeError("Expecting value", "x", 0)
    assert catches(requests.exceptions.JSONDecodeError, top)
    assert catches(requests.JSONDecodeError, module_level)
    assert repr(top) == "JSONDecodeError('Expecting value: line 1 column 1 (char 0)')"
    assert repr(module_level) == repr(top)


def test_timeout_catches_both_kinds_of_timeout_but_connection_error_only_one():
    with pytest.raises(requests.Timeout):
        raise requests.ConnectTimeout("connect")
    with pytest.raises(requests.Timeout):
        raise requests.ReadTimeout("read")
    with pytest.raises(requests.ConnectionError):
        raise requests.ConnectTimeout("connect")
    assert not catches(requests.ConnectionError, requests.ReadTimeout("read"))
    assert not catches(requests.ConnectTimeout, requests.ReadTimeout("read"))
    assert not catches(requests.ReadTimeout, requests.ConnectTimeout("connect"))


def test_exceptions_of_the_library_are_not_the_builtin_ones_of_the_same_name():
    assert not catches(builtins.ConnectionError, requests.ConnectionError("down"))
    assert not catches(requests.ConnectionError, builtins.ConnectionError("down"))
    assert not catches(TimeoutError, requests.Timeout("slow"))
    assert not catches(requests.Timeout, TimeoutError("slow"))
    assert not catches(requests.RequestException, OSError("plain"))


def test_url_errors_are_value_errors_and_others_are_not():
    for error in (
        requests.exceptions.MissingSchema("m"),
        requests.exceptions.InvalidSchema("s"),
        requests.exceptions.InvalidURL("u"),
        requests.exceptions.InvalidProxyURL("p"),
        requests.exceptions.InvalidHeader("h"),
    ):
        assert catches(ValueError, error)
        assert catches(requests.RequestException, error)
    for error in (
        requests.HTTPError("h"),
        requests.URLRequired("u"),
        requests.TooManyRedirects("t"),
        requests.exceptions.InvalidJSONError("j"),
        requests.exceptions.ChunkedEncodingError("c"),
    ):
        assert not catches(ValueError, error)
        assert catches(requests.RequestException, error)


def test_url_without_scheme_raises_an_error_caught_at_every_level():
    for catcher in (
        requests.exceptions.MissingSchema,
        requests.RequestException,
        ValueError,
        OSError,
    ):
        with pytest.raises(catcher):
            requests.Request("GET", "example.com/path").prepare()
    try:
        requests.Request("GET", "example.com/path").prepare()
    except requests.RequestException as error:
        assert isinstance(error, requests.exceptions.MissingSchema)
        assert not isinstance(error, requests.exceptions.InvalidURL)
        assert error.request is None
        assert error.response is None
