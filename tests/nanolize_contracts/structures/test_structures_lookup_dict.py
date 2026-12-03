"""Behavior of requests.structures.LookupDict through its public interface.

The populated lookup used here is ``requests.codes``, the lookup of status
codes by name that the package offers.
"""

import pytest

import requests
from requests.structures import LookupDict


@pytest.mark.parametrize(
    "args, expected",
    (
        (("test",), "<lookup 'test'>"),
        (("status_codes",), "<lookup 'status_codes'>"),
        (("",), "<lookup ''>"),
        ((), "<lookup 'None'>"),
        ((None,), "<lookup 'None'>"),
        ((5,), "<lookup '5'>"),
    ),
)
def test_repr_shows_the_name_given(args, expected):
    lookup = LookupDict(*args)
    assert repr(lookup) == expected


def test_name_can_be_given_by_keyword_and_is_kept():
    lookup = LookupDict(name="colours")
    assert lookup.name == "colours"
    assert repr(lookup) == "<lookup 'colours'>"
    assert LookupDict().name is None


def test_new_lookup_is_an_empty_dict():
    lookup = LookupDict("test")
    assert isinstance(lookup, dict)
    assert len(lookup) == 0
    assert list(lookup) == []


@pytest.mark.parametrize("key", ("not_a_key", "", "OK", "bad gateway"))
def test_getitem_of_an_unknown_key_is_none_on_a_new_lookup(key):
    lookup = LookupDict("test")
    assert lookup[key] is None


def test_get_of_an_unknown_key_returns_the_default():
    lookup = LookupDict("test")
    assert lookup.get("not_a_key") is None
    assert lookup.get("not_a_key", None) is None
    assert lookup.get("not_a_key", 404) == 404
    assert lookup.get("not_a_key", default="fallback") == "fallback"
    assert lookup.get("", 0) == 0


def test_attribute_access_of_an_unknown_name_raises_attribute_error():
    lookup = LookupDict("test")
    with pytest.raises(AttributeError) as excinfo:
        lookup.not_a_key
    assert str(excinfo.value) == "'LookupDict' object has no attribute 'not_a_key'"
    assert hasattr(lookup, "not_a_key") is False
    assert getattr(lookup, "not_a_key", "fallback") == "fallback"


def test_getattr_method_of_an_unknown_name_raises_attribute_error():
    lookup = LookupDict("test")
    with pytest.raises(AttributeError) as excinfo:
        lookup.__getattr__("missing_name")
    assert str(excinfo.value) == "'LookupDict' object has no attribute 'missing_name'"


def test_status_codes_lookup_repr():
    assert repr(requests.codes) == "<lookup 'status_codes'>"
    assert isinstance(requests.codes, LookupDict)


@pytest.mark.parametrize(
    "key, value",
    (
        ("ok", 200),
        ("not_found", 404),
        ("bad_gateway", 502),
        ("not_a_key", None),
        ("", None),
    ),
)
def test_status_codes_getitem_and_get(key, value):
    assert requests.codes[key] == value
    assert requests.codes.get(key) == value


def test_status_codes_get_uses_default_only_for_unknown_keys():
    assert requests.codes.get("ok", 7) == 200
    assert requests.codes.get("not_a_key", 7) == 7
    assert requests.codes.get("not_a_key", default="x") == "x"
    assert requests.codes.get("bad_gateway", default=None) == 502


def test_status_codes_getattr_method_and_attribute_access():
    assert requests.codes.__getattr__("ok") == 200
    assert requests.codes.__getattr__("bad_gateway") == 502
    assert requests.codes.ok == 200
    assert hasattr(requests.codes, "bad_gateway") is True
    assert hasattr(requests.codes, "not_a_key") is False
    with pytest.raises(AttributeError) as excinfo:
        requests.codes.__getattr__("not_a_key")
    assert str(excinfo.value) == "'LookupDict' object has no attribute 'not_a_key'"
    with pytest.raises(AttributeError):
        requests.codes.not_a_key


def test_lookups_are_repeatable_and_unknown_keys_are_not_remembered():
    lookup = LookupDict("test")
    assert lookup["missing"] is None
    assert lookup.get("missing", 1) == 1
    # Asking for an unknown key stores nothing: the same questions get the same answers.
    assert lookup["missing"] is None
    assert lookup.get("missing", 2) == 2
    assert hasattr(lookup, "missing") is False
    assert len(lookup) == 0
    assert repr(lookup) == "<lookup 'test'>"


def test_two_lookups_keep_their_own_names():
    first = LookupDict("first")
    second = LookupDict("second")
    assert repr(first) == "<lookup 'first'>"
    assert repr(second) == "<lookup 'second'>"
    assert first.name == "first"
    assert second.name == "second"
