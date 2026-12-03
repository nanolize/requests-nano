"""LookupDict entries are the attributes a user gives the lookup object."""

import pytest

from requests.structures import LookupDict


def make_lookup():
    lookup = LookupDict("test")
    lookup.bad_gateway = 502
    lookup.teapot = "418"
    return lookup


@pytest.mark.parametrize(
    "key, value",
    (
        ("bad_gateway", 502),
        ("teapot", "418"),
        ("not_a_key", None),
        ("BAD_GATEWAY", None),
    ),
)
def test_getitem_and_get_return_the_attribute_or_none(key, value):
    lookup = make_lookup()
    assert lookup[key] == value
    assert lookup.get(key) == value


def test_get_default_is_used_only_for_unknown_keys():
    lookup = make_lookup()
    assert lookup.get("bad_gateway", 1) == 502
    assert lookup.get("not_a_key", 1) == 1
    assert lookup.get("not_a_key", default="x") == "x"


def test_attribute_access_and_getattr_method():
    lookup = make_lookup()
    assert lookup.bad_gateway == 502
    assert lookup.__getattr__("bad_gateway") == 502
    assert lookup.__getattr__("teapot") == "418"
    assert hasattr(lookup, "bad_gateway") is True
    assert hasattr(lookup, "not_a_key") is False
    assert getattr(lookup, "not_a_key", None) is None
    with pytest.raises(AttributeError) as excinfo:
        lookup.__getattr__("not_a_key")
    assert str(excinfo.value) == "'LookupDict' object has no attribute 'not_a_key'"


def test_a_value_set_again_replaces_the_earlier_one():
    lookup = make_lookup()
    assert lookup["bad_gateway"] == 502
    lookup.bad_gateway = 599
    assert lookup["bad_gateway"] == 599
    assert lookup.get("bad_gateway", 0) == 599
    assert lookup.bad_gateway == 599
    # The other entry is untouched.
    assert lookup["teapot"] == "418"


def test_an_entry_of_none_is_returned_by_get_instead_of_the_default():
    lookup = LookupDict("test")
    lookup.nothing = None
    assert lookup["nothing"] is None
    assert lookup.get("nothing", "fallback") is None
    assert hasattr(lookup, "nothing") is True


def test_entries_do_not_change_repr_or_other_lookups():
    lookup = make_lookup()
    other = LookupDict("other")
    assert repr(lookup) == "<lookup 'test'>"
    assert other["bad_gateway"] is None
    assert other.get("teapot", "none") == "none"
    assert hasattr(other, "bad_gateway") is False
